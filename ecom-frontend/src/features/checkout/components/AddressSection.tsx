import { MapPin } from 'lucide-react';
import { Link } from 'react-router';
import { useMarketplace } from '../../../app/providers/MarketplaceProvider';

type Props = { selected: string; onChange: (id: string) => void };

export function AddressSection({ selected, onChange }: Props) {
  const { addresses } = useMarketplace();

  return (
    <section className="checkout-card">
      <h2>
        <MapPin size={20} /> Địa chỉ nhận hàng
      </h2>
      {addresses.length === 0 ? (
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
                  {a.recipient} · {a.phone}
                </strong>
                <small>
                  {a.line1}, {a.ward}, {a.city}
                </small>
                {a.isDefault && <em>Mặc định</em>}
              </span>
            </label>
          ))}
        </div>
      )}
    </section>
  );
}
