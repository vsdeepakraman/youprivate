import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import ProfileSelect from "./pages/ProfileSelect";
import ParentLogin from "./pages/ParentLogin";
import ParentDashboard from "./pages/ParentDashboard";
import ChildHome from "./pages/ChildHome";
import ChildSearch from "./pages/ChildSearch";
import ChildPlayer from "./pages/ChildPlayer";
import ChildLockout from "./pages/ChildLockout";

export default function App() {
  return (
    <BrowserRouter>
      <Routes>
        <Route path="/" element={<ProfileSelect />} />
        <Route path="/parent/login" element={<ParentLogin />} />
        <Route path="/parent" element={<ParentDashboard />} />
        <Route path="/child" element={<ChildHome />} />
        <Route path="/child/search" element={<ChildSearch />} />
        <Route path="/child/watch/:videoId" element={<ChildPlayer />} />
        <Route path="/child/locked" element={<ChildLockout />} />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </BrowserRouter>
  );
}
