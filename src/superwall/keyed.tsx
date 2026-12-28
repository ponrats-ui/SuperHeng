import { SuperwallProvider, usePlacement, useSuperwall } from 'expo-superwall';
import { type ReactNode, useCallback, useRef } from 'react';
import { Alert, Platform } from 'react-native';

import { UpgradeContext } from './action';

/**
 * The one file that touches the Superwall SDK. It is loaded lazily from
 * `root.native.tsx`, so web bundles and builds without the native module never
 * import it.
 *
 * Superwall owns the purchase, so there is no purchase controller here: the
 * stored fallback runs only when the SDK skips or errors, never after a paywall
 * has been presented.
 */

const UNAVAILABLE = 'Upgrade is not available right now.';

function Bridge({ children }: { children: ReactNode }) {
  const isConfigured = useSuperwall((state) => state.isConfigured);
  const fallbackRef = useRef<(() => void) | null>(null);

  // Runs the stored fallback once, then forgets it.
  const recover = useCallback(() => {
    const fallback = fallbackRef.current;
    fallbackRef.current = null;
    fallback?.();
  }, []);

  const clear = useCallback(() => {
    fallbackRef.current = null;
  }, []);

  const { registerPlacement } = usePlacement({
    onSkip: recover,
    onError: recover,
    onPresent: clear,
    onDismiss: clear,
  });

  const upgrade = useCallback(
    async (original?: () => void) => {
      fallbackRef.current = original ?? (() => Alert.alert('Upgrade', UNAVAILABLE));
      try {
        await registerPlacement({ placement: 'campaign_trigger' });
      } catch {
        recover();
      }
    },
    [registerPlacement, recover]
  );

  return (
    <UpgradeContext.Provider value={isConfigured ? upgrade : null}>{children}</UpgradeContext.Provider>
  );
}

export function Keyed({ appKey, children }: { appKey: string; children: ReactNode }) {
  return (
    <SuperwallProvider
      apiKeys={{ [Platform.OS]: appKey }}
      options={{ testModeBehavior: __DEV__ ? 'always' : 'automatic' }}>
      <Bridge>{children}</Bridge>
    </SuperwallProvider>
  );
}
