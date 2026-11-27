import { MapPin } from 'lucide-react';
import { Link } from 'react-router';
import type { AddressRead } from '../../../lib/api/services/usersService';

type Props = {
  addresses: AddressRead[];
  loading: boolean;
  selected: string;
  onChange: (id: string) => void;
};

export function AddressSection({ addresses, loading, selected, onChange }: Props) {
  return (
    <section className="checkout-card">
      <h2>
        <MapPin size={20} /> Địa chỉ nhận hàng
      </h2>
      {loading ? (
        <p role="status" style={{ color: 'var(--text-secondary)' }}>Đang tải địa chỉ...</p>
      ) : addresses.length === 0 ? (
        <div style={{ padding: '12px 0' }}>
          <p style={{ color: 'var(--text-secondary)' }}>
            Bạn chưa có địa chỉ nhận hàng nào được lưu trong tài khoản.
          </p>
          <Link
            to="/account/addresses"
            className="mini-link"
            style={{ marginTop: 8, display: 'inline-block' }}
          >
            + Quản lý sổ địa chỉ giao hàng →
          </Link>
        </div>
      ) : (
        <div className="checkout-options">
          {addresses.map((a) => (
            <label className="checkout-option" key={a.id}>
              <input
                type="radio"
                name="address"
                checked={a.id === selected}
                onChange={() => onChange(a.id)}
              />
              <span>
                <strong>
                  {a.recipient_name} · {a.recipient_phone}
                </strong>
                <small>
                  {[a.address_line, a.ward, a.district, a.province].filter(Boolean).join(', ')}
                </small>
                {a.is_default && <em>Mặc định</em>}
              </span>
            </label>
          ))}
        </div>
      )}
    </section>
  );
}
