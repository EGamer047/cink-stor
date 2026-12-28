export type OAuthProvider = "gdrive" | "onedrive";

export function isOAuthProvider(protocol: string): protocol is OAuthProvider {
 return protocol === "gdrive" || protocol === "onedrive";
}

export function megaCredentials(user: string, password: string) {
 return {user: user.trim(), pass: password};
}
