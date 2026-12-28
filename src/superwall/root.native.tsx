import { requireOptionalNativeModule } from 'expo';
import type { ReactNode } from 'react';
import { Platform } from 'react-native';

import keys from './public';

/**
 * Native root: mounts Superwall only when this platform has a public key and
 * the native module is in the build (a dev client or a release build, not
 * Expo Go). Otherwise the app renders as-is.
 */
export function WallRoot({ children }: { children: ReactNode }) {
  const key = Platform.OS === 'ios' ? keys.ios : Platform.OS === 'android' ? keys.android : '';

  if (!key || !requireOptionalNativeModule('SuperwallExpo')) {
    return <>{children}</>;
  }

  const { Keyed } = require('./keyed') as typeof import('./keyed');

  return <Keyed appKey={key}>{children}</Keyed>;
}
