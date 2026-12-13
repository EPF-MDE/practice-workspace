function namesNoSite(site: string): boolean {
  const host = site.slice(site.lastIndexOf("@") + 1);
  if (/^(:.*)?$/.test(host)) return true;
  return /[[\]]/.test(host) && !/^\[[0-9a-f:.]+\](:.*)?$/i.test(host);
}

export function whatToCorrect(given: string): string | null {
  const link = given.trim();
  const site = /^https:\/\/([^/?#]*)/i.exec(link)?.[1];
  if (site === undefined) return "Give an address that starts with https://";
  if (/\s/.test(link)) return "Give one address, with no space in it";
  if (namesNoSite(site))
    return "This address names no site: give the whole address, such as https://example.com/my-work";
  if (site.includes("@"))
    return "This address carries a user name or a password: remove what stands before the @";
  return null;
}
