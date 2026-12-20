// The thread the palette is tuned in: a question in, then each answer as it gets better, then "done".

import { solve, type Question, type Reply } from "./solve";

const reply = (message: Reply): void => {
  self.postMessage(message);
};

self.onmessage = ({ data }: MessageEvent<Question>) => {
  solve(data, reply);
  reply("done");
};
