export function scoreRecommendation(similarity, audience, reception, popularityWeight) {
  const prominence = 1 - popularityWeight + popularityWeight * audience;
  return Math.pow(similarity, 1.18) * prominence * (.87 + .13 * reception);
}
