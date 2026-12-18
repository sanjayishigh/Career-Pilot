// Static illustrative chart & preview figures used exclusively on the public marketing landing page.
export const resume = {
  technicalSkills: [
    { name: "TypeScript", level: 92 },
    { name: "React", level: 90 },
    { name: "Python", level: 78 },
    { name: "PostgreSQL", level: 74 },
    { name: "FastAPI", level: 70 },
  ],
};

export const activity30d = Array.from({ length: 30 }, (_, i) => {
  const d = new Date(2026, 8, 29 + i);
  const applied = [0, 1, 0, 2, 1, 0, 0, 1, 2, 1, 0, 0, 1, 1, 0, 2, 1, 0, 0, 1, 0, 1, 2, 1, 0, 0, 1, 1, 0, 1][i] ?? 0;
  const replies = [0, 0, 1, 0, 0, 1, 0, 0, 0, 1, 1, 0, 0, 0, 1, 0, 0, 1, 0, 0, 1, 0, 0, 1, 0, 1, 0, 0, 1, 1][i] ?? 0;
  return { date: d.toLocaleDateString("en-US", { month: "short", day: "numeric" }), applied, replies };
});
