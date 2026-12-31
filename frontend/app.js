const file = document.querySelector("#file");
const preview = document.querySelector("#preview");
const generate = document.querySelector("#generate");
const status = document.querySelector("#status");
const download = document.querySelector("#download");
const reset = document.querySelector("#reset");
let previewURL, viewer, model, home;
const mode = document.querySelector("#mode");
const right = document.querySelector("#right");
const top = document.querySelector("#top");
const analyzeButton = document.querySelector("#analyze");
const analysisPanel = document.querySelector("#analysis-panel");
const description = document.querySelector("#description");
const planPanel = document.querySelector("#plan-panel");
const planEditor = document.querySelector("#plan");
const makePlan = document.querySelector("#make-plan");
const guided = document.querySelector("#guided");
function updateReady() {
  const valid = f => f && ["image/jpeg", "image/png"].includes(f.type) && f.size <= 10 * 1024 * 1024;
  analyzeButton.hidden = mode.value === "dice";
  analyzeButton.disabled = !valid(file.files[0]);
  if (mode.value === "dice") { generate.disabled = false; return; }
  generate.disabled = !valid(file.files[0]) || (mode.value === "multiview" && (!valid(right.files[0]) || !valid(top.files[0])));
}
mode.addEventListener("change", () => {
  const multi = mode.value === "multiview";
  const dice = mode.value === "dice";
  document.querySelector("#dice-help").hidden = !dice;
  document.querySelector(".upload").hidden = dice;
  file.hidden = dice;
  preview.hidden = dice || !file.files[0];
  generate.textContent = dice ? "Generate Dice" : "Generate 3D model";
  document.querySelector("#extra-views").hidden = !multi;
  document.querySelector("#view-help").hidden = !multi;
  updateReady();
});
right.addEventListener("change", updateReady);
top.addEventListener("change", updateReady);

function message(text) { status.textContent = text; }
file.addEventListener("change", () => {
  analysisPanel.hidden = true;
  planPanel.hidden = true;
  planEditor.value = "";
  description.value = "";
  if (previewURL) URL.revokeObjectURL(previewURL);
  const selected = file.files[0];
  preview.hidden = true;
  generate.disabled = true;
  if (!selected) { message("Select an image to begin."); return; }
  if (!["image/jpeg", "image/png"].includes(selected.type) || selected.size > 10 * 1024 * 1024) {
    message("Choose a JPEG or PNG smaller than 10 MiB."); return;
  }
  previewURL = URL.createObjectURL(selected);
  preview.src = previewURL;
  preview.hidden = false;
  updateReady();
  message("Image selected.");
  preview.onload = () => {
    if (mode.value === "single" && Math.min(preview.naturalWidth, preview.naturalHeight) < 512)
      message("Low-resolution image. A sharper original photo may improve shape and detail.");
  };
});

async function initViewer() {
  if (viewer) return viewer;
  const THREE = await import("three");
  const { OrbitControls } = await import("three/addons/controls/OrbitControls.js");
  const { GLTFLoader } = await import("three/addons/loaders/GLTFLoader.js");
  const element = document.querySelector("#viewer");
  const scene = new THREE.Scene();
  scene.background = new THREE.Color(0x111722);
  const camera = new THREE.PerspectiveCamera(45, 1, 0.01, 10000);
  const renderer = new THREE.WebGLRenderer({ antialias: true });
  renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
  element.appendChild(renderer.domElement);
  const controls = new OrbitControls(camera, renderer.domElement);
  controls.enableDamping = true;
  scene.add(new THREE.HemisphereLight(0xffffff, 0x667799, 2.5));
  const light = new THREE.DirectionalLight(0xffffff, 1.4);
  light.position.set(3, 5, 4);
  scene.add(light);
  const rear = new THREE.DirectionalLight(0xffffff, 1.4);
  rear.position.set(-3, 4, -4);
  scene.add(rear);
  const fill = new THREE.DirectionalLight(0xffffff, 0.55);
  fill.position.set(-4, 1, 2);
  scene.add(fill);
  function resize() {
    const { clientWidth: w, clientHeight: h } = element;
    camera.aspect = w / Math.max(h, 1);
    camera.updateProjectionMatrix();
    renderer.setSize(w, h);
  }
  new ResizeObserver(resize).observe(element);
  resize();
  renderer.setAnimationLoop(() => { controls.update(); renderer.render(scene, camera); });
  viewer = { THREE, scene, camera, controls, loader: new GLTFLoader() };
  return viewer;
}

function disposeObject(object) {
  object.traverse(child => {
    child.geometry?.dispose();
    if (child.material) {
      for (const material of Array.isArray(child.material) ? child.material : [child.material]) {
        for (const value of Object.values(material)) if (value?.isTexture) value.dispose();
        material.dispose();
      }
    }
  });
}

async function showModel(url) {
  const v = await initViewer();
  const gltf = await v.loader.loadAsync(url);
  if (model) { v.scene.remove(model); disposeObject(model); }
  model = gltf.scene;
  v.scene.add(model);
  const box = new v.THREE.Box3().setFromObject(model);
  const center = box.getCenter(new v.THREE.Vector3());
  const size = box.getSize(new v.THREE.Vector3()).length() || 1;
  home = { center, position: center.clone().add(new v.THREE.Vector3(1, .7, 1).normalize().multiplyScalar(size * 1.5)) };
  resetView();
  document.querySelector("#placeholder").hidden = true;
  reset.disabled = false;
}

function resetView() {
  if (!viewer || !home) return;
  viewer.camera.position.copy(home.position);
  viewer.controls.target.copy(home.center);
  viewer.controls.update();
}
reset.addEventListener("click", resetView);

analyzeButton.addEventListener("click", async () => {
  if (!file.files[0]) return;
  const selected = file.files[0];
  analyzeButton.disabled = true;
  file.disabled = mode.disabled = generate.disabled = true;
  message("Analyzing locally with Moondream…");
  try {
    const body = new FormData();
    body.append("file", selected);
    const result = await jsonRequest("/v1/analyze", { method: "POST", body });
    description.value = result.description || "";
    analysisPanel.hidden = false;
    message("Analysis ready. Review and edit the description.");
  } catch (error) {
    message("Analysis failed: " + error.message);
  } finally {
    file.disabled = mode.disabled = false;
    updateReady();
  }
});

function postJSON(url, data) {
  return jsonRequest(url, { method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify(data) });
}
description.addEventListener("input", () => {
  planPanel.hidden = true;
  planEditor.value = "";
});
makePlan.addEventListener("click", async () => {
  makePlan.disabled = true;
  message("Creating geometry plan with local AI…");
  try {
    const plan = await postJSON("/v1/plan", {description: description.value});
    planEditor.value = JSON.stringify(plan, null, 2);
    planPanel.hidden = false;
    message("Review the geometry plan before generating.");
  } catch (error) { message("Plan failed: " + error.message); }
  finally { makePlan.disabled = false; }
});
guided.addEventListener("click", async () => {
  guided.disabled = makePlan.disabled = generate.disabled = true;
  download.hidden = true;
  try {
    const job = await postJSON("/v1/guided", JSON.parse(planEditor.value));
    await watchJob(job);
  } catch (error) { message("Error: " + error.message); }
  finally { guided.disabled = makePlan.disabled = false; updateReady(); }
});

async function jsonRequest(url, options) {
  const response = await fetch(url, options);
  if (!response.ok) {
    const body = await response.json().catch(() => ({}));
    throw new Error(typeof body.detail === "string" ? body.detail : "Request failed (" + response.status + ")");
  }
  return response.json();
}


generate.addEventListener("click", async () => {
  if (mode.value !== "dice" && !file.files[0]) return;
  generate.disabled = true;
  file.disabled = mode.disabled = right.disabled = top.disabled = true;
  download.hidden = true;
  message("Submitting image…");
  try {
    const body = new FormData();
    if (mode.value !== "dice") body.append("file", file.files[0]);
    body.append("mode", mode.value);
    if (!analysisPanel.hidden) body.append("description", description.value);
    if (mode.value === "multiview") {
      body.append("quality", document.querySelector("#quality").value);
      body.append("right", right.files[0]);
      body.append("top", top.files[0]);
    }
    const job = mode.value === "dice"
      ? await jsonRequest("/v1/dice", {method: "POST"})
      : await jsonRequest("/v1/jobs", {method: "POST", body});
    await watchJob(job);
  } catch (error) {
    message("Error: " + error.message);
  } finally {
    file.disabled = mode.disabled = right.disabled = top.disabled = false;
    updateReady();
  }
});

async function watchJob(job) {
  while (true) {
    const state = await jsonRequest(job.status_url);
    message("Job " + state.status + " · " + job.job_id);
    if (state.status === "failed") throw new Error(state.error || "Generation failed");
    if (state.status === "completed") {
      download.href = state.download_url;
      download.download = "mesh.glb";
      download.hidden = false;
      try {
        await showModel(state.download_url);
        message("Model ready.");
      } catch (error) {
        message("Model is ready to download. Preview could not load: " + error.message);
      }
      return;
    }
    await new Promise(resolve => setTimeout(resolve, 2000));
  }
}
