const videos = document.querySelectorAll(".video-grid video");

for (const activeVideo of videos) {
  activeVideo.addEventListener("play", () => {
    for (const video of videos) {
      if (video !== activeVideo && !video.paused) video.pause();
    }
  });
}
