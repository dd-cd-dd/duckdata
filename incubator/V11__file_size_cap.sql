-- Cloudflare Pages caps one served asset at 25 MiB, and the lake is published there. DuckLake only
-- rolls to a new file once a write has passed the target, so files overshoot it by up to one row
-- group (~7.6 MB): 15 MB keeps every new file under ~22 MiB. V1's 20 MB left 67 HMDA files over the cap.
call lake.set_option('target_file_size', '15MB');
