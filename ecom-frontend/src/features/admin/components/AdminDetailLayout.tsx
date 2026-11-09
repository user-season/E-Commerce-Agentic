import type { ReactNode } from 'react';
import { Link } from 'react-router';
import { PageHeading } from '../../marketplace/components/WorkspaceLayout';
import '../admin-detail.css';

interface Props {
  title: string;
  backTo: string;
  loading: boolean;
  error: string;
  retry: () => void;
  children: ReactNode;
}

export function AdminDetailLayout({ title, backTo, loading, error, retry, children }: Props) {
  return <>
    <PageHeading title={title} description="Thông tin chi tiết dành cho quản trị viên." />
    <Link className="mini-link admin-detail-back" to={backTo}>← Quay lại danh sách</Link>
    {loading ? <div className="workspace-card" role="status">Đang tải chi tiết…</div>
      : error ? <div className="workspace-card" role="alert"><p>{error}</p><button type="button" onClick={retry}>Thử lại</button></div>
      : children}
  </>;
}

export function DetailFields({ fields }: { fields: Array<[string, ReactNode]> }) {
  return <dl className="admin-detail-fields">{fields.map(([label, value]) =>
    <div key={label}><dt>{label}</dt><dd>{value === null || value === undefined || value === '' ? 'Chưa có thông tin' : value}</dd></div>,
  )}</dl>;
}

export function detailDate(value: string | null | undefined) {
  return value ? new Date(value).toLocaleString('vi-VN') : null;
}
