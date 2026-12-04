import { ThemeProvider } from "@/components/apx/theme-provider";
import { QueryClient } from "@tanstack/react-query";
import { createRootRouteWithContext, Outlet } from "@tanstack/react-router";
import { Toaster } from "sonner";

import { Shell } from "@/components/shell";

export const Route = createRootRouteWithContext<{ queryClient: QueryClient }>()({
  component: () => (
    <ThemeProvider defaultTheme="light" storageKey="apx-ui-theme">
      <Shell>
        <Outlet />
      </Shell>
      <Toaster richColors />
    </ThemeProvider>
  ),
});
