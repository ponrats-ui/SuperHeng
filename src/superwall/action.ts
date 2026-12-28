import { createContext } from 'react';

/**
 * Starts the upgrade flow. The optional fallback is what runs when Superwall
 * cannot show a paywall (no key, native module missing, skipped or error).
 */
export const UpgradeContext = createContext<null | ((fallback?: () => void) => Promise<void>)>(null);
