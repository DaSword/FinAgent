import { Route, Routes } from "react-router-dom";
import { NewThread } from "./routes/NewThread";
import { Thread } from "./routes/Thread";
import { Design } from "./routes/Design";

export function App() {
  return (
    <Routes>
      <Route path="/" element={<NewThread />} />
      <Route path="/t/:threadId" element={<Thread />} />
      <Route path="/_design" element={<Design />} />
      <Route path="*" element={<NewThread />} />
    </Routes>
  );
}
