
import { renderToString } from "react-dom/server";
import { StaticRouter } from "react-router-dom/server.js";
import { Route, Routes } from "react-router-dom";
import { AuthProvider } from "./lib/auth.jsx";
import PublicLayout from "./components/layouts/PublicLayout.jsx";
import Home from "./pages/Home.jsx";
import Budget from "./pages/Budget.jsx";
import Financing from "./pages/Financing.jsx";
import ProjectManagers from "./pages/ProjectManagers.jsx";
import SubTradeBids from "./pages/SubTradeBids.jsx";
import Suppliers from "./pages/Suppliers.jsx";

// Public marketing routes only. No browser API requests, account data or dashboard routes.
const routes = [
  ["/",Home,"Verified contractors in Barrie & Simcoe County","Explore HomeLink contractor matching in Barrie and Simcoe County."],
  ["/budget",Budget,"Renovation budget planner","Explore renovation budgeting and project planning with HomeLink."],
  ["/financing",Financing,"Renovation financing","Explore financing options for renovation projects."],
  ["/project-managers",ProjectManagers,"Project managers","Explore project management support for your renovation."],
  ["/sub-trade-bids",SubTradeBids,"Sub-trade bids","Explore the HomeLink sub-trade bidding network."],
  ["/suppliers",Suppliers,"Suppliers","Explore HomeLink supplier partnerships."],
];
const basename=import.meta.env.BASE_URL.replace(/\/$/,"") || "/";
export function renderPublicPages(){
  return routes.map(([path,Component,title,description])=>{
    const location=(basename==="/"?"":basename)+path;
    const html=renderToString(
      <StaticRouter basename={basename} location={location}><AuthProvider><Routes>
        <Route element={<PublicLayout />}><Route path={path} element={<Component />} /></Route>
      </Routes></AuthProvider></StaticRouter>
    );
    // No uncontrolled submissions before React mounts. Keep semantic copy and normal anchors.
    const safe=html.replace(/<form\b[^>]*>[\s\S]*?<\/form>/gi,
      '<p>Enable JavaScript to use this interactive form.</p>')
      .replace(/<button\b[^>]*>[\s\S]*?<\/button>/gi,"");
    return {path,title:"HomeLink · "+title,description,html:safe};
  });
}
