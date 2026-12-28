/**
 * Superwall public API keys, read from the Expo environment.
 *
 * Only publishable `pk_...` keys are accepted: the app ships these values in
 * the bundle, so anything else (a secret key, an empty string) is treated as
 * "not configured" and the paywall stays off.
 */

type SuperwallKeys = {
  ios: string;
  android: string;
};

function readPublicKey(value: string | undefined): string {
  return typeof value === 'string' && value.startsWith('pk_') ? value : '';
}

const keys: SuperwallKeys = {
  ios: readPublicKey(process.env.EXPO_PUBLIC_SUPERWALL_IOS_KEY),
  android: readPublicKey(process.env.EXPO_PUBLIC_SUPERWALL_ANDROID_KEY),
};

export default keys;
