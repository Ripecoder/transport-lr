import { createBrowserRouter, RouterProvider, Navigate, Outlet } from "react-router-dom";
import { useAuth } from "@/context/AuthContext";
import Login from "@/pages/Login";
import Layout from "@/pages/Layout";
import Dashboard from "@/pages/Dashboard";
import LRCreate from "@/pages/LRCreate";
import LRDetail from "@/pages/LRDetail";
import Settings from "@/pages/Settings";
import Tracking from "@/pages/Tracking";
import Parties from "@/pages/Parties";
import PartyDetail from "@/pages/PartyDetail";

const Protected = ({ element }: { element: React.ReactNode }) => {
  const { user, loading } = useAuth();
  if (loading) return null;
  return user ? element : <Navigate to="/login" replace />;
};

const router = createBrowserRouter([
  { path: "/login", element: <Login /> },
  { path: "/track/:token", element: <Tracking /> },
  {
    path: "/",
    element: <Protected element={<Layout />} />,
    children: [
      { index: true, element: <Dashboard /> },
      { path: "create", element: <LRCreate /> },
      { path: "create/:id", element: <LRCreate /> },
      { path: "lrs/:id", element: <LRDetail /> },
      { path: "parties", element: <Parties /> },
      { path: "parties/:id", element: <PartyDetail /> },
      { path: "settings", element: <Settings /> },
    ],
  },
]);

export default function App() {
  return <RouterProvider router={router} />;
}
