import type { ReactNode } from "react";
import { RequireCustomerAuth } from "./RequireCustomerAuth";

/**
 * RequireDemoAuth – Đã được nâng cấp để phân quyền thực tế với RequireCustomerAuth.
 * Đảm bảo backward compatibility cho các file đang import RequireDemoAuth.
 */
export function RequireDemoAuth({ children }: { children: ReactNode }) {
  return <RequireCustomerAuth>{children}</RequireCustomerAuth>;
}
