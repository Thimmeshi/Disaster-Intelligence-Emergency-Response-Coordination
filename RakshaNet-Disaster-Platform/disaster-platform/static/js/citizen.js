let userLat = 12.9716, userLng = 77.5946;
let cameraStream = null;
let capturedPhotoBlob = null;
let capturedPhotoFileName = null;

const cameraStreamEl = document.getElementById('cameraStream');
const cameraGpsLabel = document.getElementById('cameraGpsLabel');
const startCameraBtn = document.getElementById('startCameraBtn');
const capturePhotoBtn = document.getElementById('capturePhotoBtn');
const retakePhotoBtn = document.getElementById('retakePhotoBtn');
const useFileBtn = document.getElementById('useFileBtn');
const photoCanvas = document.getElementById('photoCanvas');
const photoInput = document.getElementById('sos_photo');

function setGpsLabel() {
  if (cameraGpsLabel) {
    cameraGpsLabel.textContent = `GPS: ${Number(userLat).toFixed(6)}, ${Number(userLng).toFixed(6)}`;
  }
}

async function captureCurrentGps() {
  return new Promise((resolve) => {
    if (!navigator.geolocation) {
      resolve(false);
      return;
    }
    navigator.geolocation.getCurrentPosition(
      (pos) => {
        userLat = pos.coords.latitude;
        userLng = pos.coords.longitude;
        window.userLat = userLat;
        window.userLng = userLng;
        setGpsLabel();
        const hint = document.getElementById('sos_location_hint');
        if (hint) hint.textContent = `📍 Using live GPS location (${userLat.toFixed(6)}, ${userLng.toFixed(6)})`;
        const locStatus = document.getElementById('photoLocStatus');
        if (locStatus) locStatus.textContent = `Live GPS locked: ${userLat.toFixed(6)}, ${userLng.toFixed(6)}`;
        resolve(true);
      },
      () => resolve(false),
      { enableHighAccuracy: true, timeout: 10000, maximumAge: 0 }
    );
  });
}

async function startCamera() {
  const ok = await captureCurrentGps();
  if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
    const locStatus = document.getElementById('photoLocStatus');
    if (locStatus) locStatus.textContent = 'Camera is not supported on this device or browser.';
    return;
  }
  try {
    cameraStream = await navigator.mediaDevices.getUserMedia({ video: { facingMode: 'environment' }, audio: false });
    if (cameraStreamEl) cameraStreamEl.srcObject = cameraStream;
    if (capturePhotoBtn) capturePhotoBtn.disabled = false;
    if (retakePhotoBtn) retakePhotoBtn.disabled = true;
    if (document.getElementById('photoLocStatus')) {
      document.getElementById('photoLocStatus').textContent = ok
        ? 'Camera ready. GPS will be stamped into the photo.'
        : 'Camera ready. GPS permission is required to stamp the photo.';
    }
  } catch (err) {
    const locStatus = document.getElementById('photoLocStatus');
    if (locStatus) locStatus.textContent = 'Unable to open camera. Please check camera permissions.';
  }
}

function stopCamera() {
  if (cameraStream) {
    cameraStream.getTracks().forEach((track) => track.stop());
    cameraStream = null;
  }
  if (cameraStreamEl) cameraStreamEl.srcObject = null;
}

function dataUrlToBlob(dataUrl) {
  const [meta, data] = dataUrl.split(',');
  const mime = meta.match(/:(.*?);/)[1];
  const binary = atob(data);
  const length = binary.length;
  const bytes = new Uint8Array(length);
  for (let i = 0; i < length; i += 1) bytes[i] = binary.charCodeAt(i);
  return new Blob([bytes], { type: mime });
}

async function capturePhoto() {
  if (!cameraStreamEl || !photoCanvas) return;
  await captureCurrentGps();
  const videoWidth = cameraStreamEl.videoWidth || 1280;
  const videoHeight = cameraStreamEl.videoHeight || 720;
  photoCanvas.width = videoWidth;
  photoCanvas.height = videoHeight;
  const ctx = photoCanvas.getContext('2d');
  ctx.drawImage(cameraStreamEl, 0, 0, videoWidth, videoHeight);

  // Visible GPS stamp on the photo itself
  const stampText = `GPS ${userLat.toFixed(6)}, ${userLng.toFixed(6)} | ${new Date().toLocaleString()}`;
  ctx.fillStyle = 'rgba(0,0,0,0.62)';
  ctx.fillRect(20, videoHeight - 80, Math.min(videoWidth - 40, 860), 56);
  ctx.font = 'bold 28px Inter, sans-serif';
  ctx.fillStyle = '#ffffff';
  ctx.fillText(stampText, 34, videoHeight - 44);

  const dataUrl = photoCanvas.toDataURL('image/jpeg', 0.92);
  capturedPhotoBlob = dataUrlToBlob(dataUrl);
  capturedPhotoFileName = `sos_${Date.now()}.jpg`;

  const previewImg = document.getElementById('photoPreviewImg');
  const previewWrap = document.getElementById('photoPreview');
  if (previewImg && previewWrap) {
    previewImg.src = dataUrl;
    previewWrap.style.display = 'block';
  }
  const locStatus = document.getElementById('photoLocStatus');
  if (locStatus) locStatus.textContent = `Photo captured with GPS stamp: ${userLat.toFixed(6)}, ${userLng.toFixed(6)}`;
  if (retakePhotoBtn) retakePhotoBtn.disabled = false;
  stopCamera();
}

if (startCameraBtn) startCameraBtn.addEventListener('click', startCamera);
if (capturePhotoBtn) capturePhotoBtn.addEventListener('click', capturePhoto);
if (retakePhotoBtn) retakePhotoBtn.addEventListener('click', async () => {
  capturedPhotoBlob = null;
  capturedPhotoFileName = null;
  if (document.getElementById('photoPreview')) document.getElementById('photoPreview').style.display = 'none';
  await startCamera();
});
if (useFileBtn) useFileBtn.addEventListener('click', () => {
  if (photoInput) photoInput.click();
});
if (photoInput) {
  photoInput.addEventListener('change', (ev) => {
    const file = ev.target.files && ev.target.files[0];
    if (!file) { document.getElementById('photoPreview').style.display = 'none'; return; }
    const reader = new FileReader();
    reader.onload = function(e) {
      const img = document.getElementById('photoPreviewImg');
      img.src = e.target.result;
      document.getElementById('photoPreview').style.display = 'block';
    };
    reader.readAsDataURL(file);
    captureCurrentGps();
  });
}

document.getElementById("useGPS").addEventListener("click", (e) => {
  e.preventDefault();
  captureCurrentGps();
});

// Auto-fetch location on load
window.addEventListener('DOMContentLoaded', () => {
  captureCurrentGps();
});

document.getElementById("sosForm").addEventListener("submit", async (e) => {
  e.preventDefault();
  const submitBtn = e.target.querySelector("button[type=submit]");
  submitBtn.disabled = true; submitBtn.textContent = "Sending…";

  const payload = {
    name: document.getElementById("sos_name").value,
    phone: document.getElementById("sos_phone").value,
    request_type: document.getElementById("sos_type").value,
    people_count: document.getElementById("sos_people").value,
    notes: document.getElementById("sos_notes").value,
    lat: userLat, lng: userLng,
  };

  try {
    const res = await fetch("/api/sos", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(payload) });
    const data = await res.json();
    if (data.success) {
      document.getElementById("sosSuccess").style.display = "block";
      const sosId = data.sos && data.sos.id;
      const photoInput = document.getElementById('sos_photo');
      let fileToUpload = null;
      let fileName = 'sos_photo.jpg';

      if (photoInput && photoInput.files && photoInput.files.length) {
        fileToUpload = photoInput.files[0];
        fileName = fileToUpload.name;
      } else if (capturedPhotoBlob) {
        fileToUpload = capturedPhotoBlob;
        fileName = capturedPhotoFileName || 'sos_capture.jpg';
      }

      if (sosId && fileToUpload) {
        const form = new FormData();
        form.append('file', fileToUpload, fileName);
        form.append('lat', userLat);
        form.append('lng', userLng);
        try {
          const up = await fetch(`/api/sos/${sosId}/photo`, { method: 'POST', body: form });
          const upj = await up.json();
          if (upj.success) {
            console.log('Photo uploaded', upj.photo);
          } else {
            console.warn('Photo upload failed', upj);
          }
        } catch (ex) { console.error('Upload error', ex); }
      }
      e.target.reset();
      document.getElementById('photoPreview').style.display = 'none';
      capturedPhotoBlob = null;
    } else {
      alert("Error: " + (data.error || "Unknown error"));
    }
  } catch (err) {
    console.error("SOS submit error", err);
  } finally {
    submitBtn.disabled = false; submitBtn.textContent = "Send SOS Request";
  }
});

window.addEventListener('beforeunload', stopCamera);
