import type { ReactNode } from 'react';

/**
 * Web / fallback root: there is no native Superwall SDK here, so the app
 * renders unchanged and every upgrade control keeps its own behaviour.
 */
export function WallRoot({ children }: { children: ReactNode }) {
  return <>{children}</>;
}
