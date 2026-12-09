// Emscripten (Pyodide) replacement for DuckDB's built-in httplib client: every request is a
// synchronous XMLHttpRequest, which a dedicated Web Worker allows without cross-origin isolation.
// Registered under the name duckdb-wasm uses ("WasmHTTPUtils"), so httpfs wraps it in its
// HTTPFSWasmUtil exactly as it does in duckdb-wasm. Header values are sent as they are (no
// encodeURI, unlike duckdb-wasm#2306), so If-Match carries the real ETag.
// Each GET reports its time to first byte (from the Resource Timing entry the browser records,
// when the server sends Timing-Allow-Origin), so httpfs's network estimator, and with it the
// Parquet prefetch cost model, works as it does with curl: without it the gap Parquet merges
// column reads across stays at its 16 KiB default, and a lake scan makes about twice the requests.
#include "duckdb/main/http/http_util.hpp"
#include "duckdb/common/exception.hpp"
#include "duckdb/main/database.hpp"
#include "duckdb_static_extension.h"

#include <emscripten.h>

namespace duckdb {

namespace {

// Runs the request and keeps the result on the JS side; returns the HTTP status, or 0 on a network
// or CORS failure (the message is then the body).
EM_JS(int, ddb_xhr_send, (const char *method, const char *url, const char *headers, const char *body, int body_len), {
	var g = globalThis;
	var enc = new TextEncoder();
	g.__ddbXhr = null;
	if (typeof XMLHttpRequest === "undefined") {
		g.__ddbXhr = {status : 0, body : enc.encode("XMLHttpRequest is not available in this JS runtime"), headers : new Uint8Array(0)};
		return 0;
	}
	var xhr = new XMLHttpRequest();
	try {
		xhr.open(UTF8ToString(method), UTF8ToString(url), false);
		xhr.responseType = "arraybuffer";
		var lines = UTF8ToString(headers).split("\n");
		for (var i = 0; i + 1 < lines.length; i += 2) {
			var name = lines[i];
			var lower = name.toLowerCase();
			if (lower === "host" || lower === "user-agent" || lower === "accept-encoding" || lower === "connection" || lower === "content-length") {
				continue;
			}
			try { xhr.setRequestHeader(name, lines[i + 1]); } catch (e) {}
		}
		var payload = body_len > 0 ? HEAPU8.slice(body, body + body_len) : null;
		xhr.send(payload);
	} catch (e) {
		g.__ddbXhr = {status : 0, body : enc.encode(String(e)), headers : new Uint8Array(0)};
		return 0;
	}
	if (xhr.status === 0) {
		g.__ddbXhr = {status : 0, body : enc.encode("network or CORS error"), headers : new Uint8Array(0)};
		return 0;
	}
	var resp = xhr.response ? new Uint8Array(xhr.response) : new Uint8Array(0);
	var ttfb = -1;
	try {
		var entries = performance.getEntriesByName(xhr.responseURL || UTF8ToString(url));
		var e = entries.length ? entries[entries.length - 1] : null;
		if (e && e.responseStart > 0 && e.responseStart >= e.startTime) {
			ttfb = (e.responseStart - e.startTime) / 1000;
		}
		// The Resource Timing buffer holds 250 entries by default and then drops new ones.
		performance.clearResourceTimings();
	} catch (e) {
	}
	g.__ddbXhr = {status : xhr.status, body : resp, headers : enc.encode(xhr.getAllResponseHeaders()), ttfb : ttfb};
	return xhr.status;
});

EM_JS(double, ddb_xhr_ttfb, (), {
	var r = globalThis.__ddbXhr;
	return r && typeof r.ttfb === "number" ? r.ttfb : -1;
});

EM_JS(int, ddb_xhr_len, (int which), {
	var r = globalThis.__ddbXhr;
	return which === 0 ? r.body.length : r.headers.length;
});

EM_JS(void, ddb_xhr_copy, (int which, char *dest), {
	var r = globalThis.__ddbXhr;
	HEAPU8.set(which === 0 ? r.body : r.headers, dest);
});

EM_JS(void, ddb_xhr_clear, (), { globalThis.__ddbXhr = null; });

string TakeXhrPart(int which) {
	string out;
	out.resize(NumericCast<idx_t>(ddb_xhr_len(which)));
	if (!out.empty()) {
		ddb_xhr_copy(which, &out[0]);
	}
	return out;
}

class XHRClient : public HTTPClient {
public:
	explicit XHRClient(const string &proto_host_port) : HTTPClient(proto_host_port) {
	}
	void Initialize(HTTPParams &) override {
	}

	unique_ptr<HTTPResponse> Send(const char *method, BaseRequest &info, const_data_ptr_t body, idx_t body_len) {
		string url = info.url;
		if (!StringUtil::StartsWith(url, "http://") && !StringUtil::StartsWith(url, "https://")) {
			url = info.proto_host_port + info.path;
		}
		string headers;
		for (auto &entry : info.headers) {
			headers += entry.first + "\n" + entry.second + "\n";
		}
		last_ttfb = -1;
		auto status = ddb_xhr_send(method, url.c_str(), headers.c_str(), reinterpret_cast<const char *>(body),
		                           NumericCast<int>(body_len));
		if (status == 0) {
			auto result = make_uniq<HTTPResponse>(HTTPStatusCode::INVALID);
			result->url = url;
			result->request_error = "XMLHttpRequest failed: " + TakeXhrPart(0);
			ddb_xhr_clear();
			return result;
		}
		auto result = make_uniq<HTTPResponse>(HTTPUtil::ToStatusCode(status));
		result->url = url;
		last_ttfb = ddb_xhr_ttfb();
		result->body = TakeXhrPart(0);
		for (auto &line : StringUtil::Split(TakeXhrPart(1), "\r\n")) {
			auto colon = line.find(':');
			if (colon == string::npos) {
				continue;
			}
			auto value = line.find_first_not_of(' ', colon + 1);
			result->headers.Append(line.substr(0, colon), value == string::npos ? string() : line.substr(value));
		}
		ddb_xhr_clear();
		return result;
	}

	unique_ptr<HTTPResponse> Get(GetRequestInfo &info) override {
		auto response = Send("GET", info, nullptr, 0);
		info.bytes_received = response->body.size();
		if (last_ttfb >= 0) {
			info.have_time_to_fst_byte = true;
			info.time_to_fst_byte_sec = last_ttfb;
		}
		if (response->HasRequestError() || static_cast<int>(response->status) >= 400) {
			if (info.response_handler) {
				info.response_handler(*response);
			}
			return response;
		}
		if (info.response_handler && !info.response_handler(*response)) {
			return response;
		}
		if (info.content_handler) {
			string body = std::move(response->body);
			response->body.clear();
			info.content_handler(const_data_ptr_cast(body.data()), body.size());
		}
		return response;
	}
	unique_ptr<HTTPResponse> Put(PutRequestInfo &info) override {
		return Send("PUT", info, info.buffer_in, info.buffer_in_len);
	}
	unique_ptr<HTTPResponse> Head(HeadRequestInfo &info) override {
		return Send("HEAD", info, nullptr, 0);
	}
	unique_ptr<HTTPResponse> Delete(DeleteRequestInfo &info) override {
		return Send("DELETE", info, nullptr, 0);
	}
	unique_ptr<HTTPResponse> Post(PostRequestInfo &info) override {
		auto response = Send("POST", info, info.buffer_in, info.buffer_in_len);
		info.buffer_out = response->body;
		return response;
	}
	unique_ptr<HTTPResponse> Options(OptionsRequestInfo &info) override {
		return Send("OPTIONS", info, nullptr, 0);
	}

private:
	//! Time to first byte of the last request in seconds, or -1 when the browser did not expose it
	double last_ttfb = -1;
};

class XHRHTTPUtil : public HTTPUtil {
public:
	string GetName() const override {
		// The name duckdb-wasm's client registers under: httpfs then wraps it (HTTPFSWasmUtil).
		return "WasmHTTPUtils";
	}
	unique_ptr<HTTPClient> InitializeClient(HTTPParams &, const string &proto_host_port) override {
		return make_uniq<XHRClient>(proto_host_port);
	}
};

} // namespace

static void RegisterXHRClient(DatabaseInstance &db) {
	db.config.SetHTTPUtil(make_shared_ptr<XHRHTTPUtil>());
}

} // namespace duckdb

extern "C" int32_t duckdb_extension_httplib_describe(duckdb_extension_descriptor *descriptor) {
	if (descriptor->version < 2) {
		descriptor->set_error(descriptor, "httplib needs descriptor layout 2");
		return 1;
	}
	descriptor->version = 2;
	descriptor->name = "httplib";
	descriptor->database_callback = reinterpret_cast<void (*)(void)>(duckdb::RegisterXHRClient);
	return 0;
}
