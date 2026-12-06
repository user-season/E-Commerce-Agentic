import type { ReactNode } from "react";
import { AlertTriangle, ArrowLeft } from "lucide-react";
import { Link } from "react-router";
import { AdminPageHeader } from "./AdminUi";
import { useErrorToast } from "../../../lib/toast";
import "../admin-detail.css";

interface Props {
  title: string;
  backTo: string;
  loading: boolean;
  error: string;
  retry: () => void;
  children: ReactNode;
}

export function AdminDetailLayout({ title, backTo, loading, error, retry, children }: Props) {
  useErrorToast(error, { id: "admin-detail-error" });
  return (
    <div className="adm-page admin-detail-page">
      <div className="admin-detail-top">
        <Link className="adm-btn adm-btn-sm admin-detail-back" to={backTo}>
          <ArrowLeft size={14} />
          Quay lại danh sách
        </Link>
      </div>
      <AdminPageHeader
        eyebrow="HỒ SƠ CHI TIẾT"
        title={title}
        description="Thông tin chi tiết dành cho quản trị viên."
      />
      {loading ? (
        <div className="adm-card adm-card-pad" role="status">
          Đang tải chi tiết…
        </div>
      ) : error ? (
        <div className="adm-alert error" role="alert">
          <span className="adm-alert-main">
            <AlertTriangle size={16} />
            <span>{error}</span>
          </span>
          <button type="button" className="adm-btn adm-btn-sm" onClick={retry}>
            Thử lại
          </button>
        </div>
      ) : (
        <div className="admin-detail-stack">{children}</div>
      )}
    </div>
  );
}

export function DetailFields({ fields }: { fields: Array<[string, ReactNode]> }) {
  return (
    <dl className="admin-detail-fields">
      {fields.map(([label, value]) => (
        <div className="admin-detail-field" key={label}>
          <dt>{label}</dt>
          <dd>
            {value === null || value === undefined || value === ""
              ? "Chưa có thông tin"
              : value}
          </dd>
        </div>
      ))}
    </dl>
  );
}

export function detailDate(value: string | null | undefined) {
  return value ? new Date(value).toLocaleString("vi-VN") : null;
}
