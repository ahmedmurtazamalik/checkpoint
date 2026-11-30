export function scoreRecommendation(similarity, audience, reception, popularityWeight) {
  // Keep audience influence bounded even when the slider is all the way up.
  const prominence = 1 - .75 * popularityWeight * (1 - audience);
  return Math.pow(similarity, 1.18) * prominence * (.87 + .13 * reception);
}
