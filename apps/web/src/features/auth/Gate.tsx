import { Navigate, Outlet, useLocation } from 'react-router';

import { useMe } from '../../api/hooks';
import { LoadingBlock } from '../../components/QueryState';

/** Route guard: `member` needs a session, `guest` is only for the signed out. */
export function Gate({ allow }: { allow: 'member' | 'guest' }) {
  const me = useMe();
  const location = useLocation();
  if (me.data === undefined) {
    return (
      <div style={{ padding: 40 }}>
        <LoadingBlock rows={4} />
      </div>
    );
  }
  if (allow === 'member' && me.data === null)
    return <Navigate to="/login" replace state={{ from: location.pathname }} />;
  if (allow === 'guest' && me.data !== null) return <Navigate to="/overview" replace />;
  return <Outlet />;
}
