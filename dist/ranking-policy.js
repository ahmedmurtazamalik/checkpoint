const EDITION_SUFFIX = /(?:^|\s+)(?:the\s+)?(?:remaster(?:ed)?|definitive|enhanced|extended|complete|ultimate|deluxe|gold|goty|game of the year|special|anniversary|collector'?s|director'?s cut|final cut|hd|redux|edition|version)$/;

export function normalizeEditionTitle(name) {
  return String(name ?? '').normalize('NFKD').replace(/\p{M}/gu, '').replace(/[\u2122\u00ae\u00a9]/g, '')
    .replace(/[\u2018\u2019`]/g, "'").replace(/\(\s*(?:19|20)\d\d\s*\)/g, ' ')
    .toLowerCase().replace(/\s+/g, ' ').trim();
}

export function stripEdition(title) {
  let previous;
  do {
    previous = title;
    title = title.replace(EDITION_SUFFIX, '');
  } while (title !== previous);
  return title;
}

export function hasEditionQualifier(name) {
  return EDITION_SUFFIX.test(normalizeEditionTitle(name));
}

export function scoreRecommendation(similarity, audience, reception, popularityWeight) {
  // Keep audience influence bounded even when the slider is all the way up.
  const prominence = 1 - .75 * popularityWeight * (1 - audience);
  return Math.pow(similarity, 1.18) * prominence * (.87 + .13 * reception);
}
