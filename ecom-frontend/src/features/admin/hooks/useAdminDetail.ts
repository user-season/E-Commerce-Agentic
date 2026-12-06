import { useEffect, useState } from 'react';
import { ApiError } from '../../../lib/api';

/** Shared detail loading with retry and protection against stale route responses. */
export function useAdminDetail<T>(id: string | undefined, fetchDetail: (id: string) => Promise<T>) {
  const [state, setState] = useState<{ id?: string; data: T | null; error: string; loading: boolean }>({
    data: null, error: '', loading: true,
  });
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    let active = true;
    if (!id) {
      setState({ id, data: null, error: 'Thiếu mã bản ghi cần xem.', loading: false });
      return;
    }
    setState({ id, data: null, error: '', loading: true });
    fetchDetail(id).then((data) => {
      if (active) setState({ id, data, error: '', loading: false });
    }).catch((cause: unknown) => {
      if (active) setState({ id, data: null, loading: false, error:
        cause instanceof ApiError && cause.status === 404
          ? 'Không tìm thấy bản ghi hoặc bản ghi đã bị xóa.'
          : cause instanceof ApiError ? cause.message : 'Không thể tải chi tiết. Vui lòng thử lại.',
      });
    });
    return () => { active = false; };
  }, [id, fetchDetail, attempt]);

  return {
    data: state.id === id ? state.data : null,
    error: state.id === id ? state.error : '',
    loading: state.id !== id || state.loading,
    retry: () => setAttempt((current) => current + 1),
  };
}
