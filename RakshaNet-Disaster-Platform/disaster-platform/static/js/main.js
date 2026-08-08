// Scroll-triggered reveal for public marketing pages.
document.addEventListener("DOMContentLoaded", () => {
  const targets = document.querySelectorAll(".feature-card, .role-card, .section-head");
  if (!targets.length) return;

  const io = new IntersectionObserver((entries) => {
    entries.forEach((entry) => {
      if (entry.isIntersecting) {
        entry.target.classList.add("reveal");
        io.unobserve(entry.target);
      }
    });
  }, { threshold: 0.12 });

  targets.forEach((el) => io.observe(el));
});
