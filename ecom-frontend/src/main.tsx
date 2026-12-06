import "./styles/workspace.css";
import React from "react";
import ReactDOM from "react-dom/client";
import { RouterProvider } from "react-router";
import { ShopProvider } from "./app/providers/ShopProvider";
import { MarketplaceProvider } from "./app/providers/MarketplaceProvider";
import { AuthProvider } from "./app/providers/AuthProvider";
import { router } from "./app/router";
import "./styles/base.css";
import "./styles/home.css";
import "./styles/product-listing.css";
import "./styles/product-detail.css";
import "./styles/cart-page.css";
import "./styles/checkout-page.css";
import "./styles/auth.css";
import "./styles/chat-widget.css";
ReactDOM.createRoot(document.getElementById("root")!).render(
  <React.StrictMode>
    <AuthProvider>
      <MarketplaceProvider>
        <ShopProvider>
          <RouterProvider router={router} />
        </ShopProvider>
      </MarketplaceProvider>
    </AuthProvider>
  </React.StrictMode>,
);
