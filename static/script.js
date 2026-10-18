/* =========================================================
   GESTURE AI
   FRESH LIVE STATUS SCRIPT
========================================================= */


/* =========================================================
   PREVIOUS ACTION
========================================================= */

let previousAction = null;


/* =========================================================
   UPDATE GESTURE DATA
========================================================= */

async function updateGestureData() {

    try {

        const response = await fetch("/gesture_data");

        if (!response.ok) {
            throw new Error("Unable to connect to gesture data");
        }

        const data = await response.json();


        /* -----------------------------------------
           STATUS
        ----------------------------------------- */

        const statusElement =
            document.getElementById("status");

        const statusTextElement =
            document.getElementById("status-text");

        if (statusElement) {

            if (statusTextElement) {
                statusTextElement.textContent =
                    data.status ?? "ACTIVE";
            }

            statusElement.classList.toggle(
                "status-active",
                (data.status ?? "ACTIVE") === "ACTIVE"
            );

            statusElement.classList.toggle(
                "status-paused",
                (data.status ?? "ACTIVE") === "PAUSED"
            );

        }


        /* -----------------------------------------
           CURRENT GESTURE
        ----------------------------------------- */

        const gestureElement =
            document.getElementById("gesture");

        if (gestureElement) {
            const currentGesture =
                data.gesture ?? "None";

            if (
                gestureElement.textContent !== currentGesture
            ) {
                gestureElement.classList.remove(
                    "gesture-transition"
                );

                void gestureElement.offsetWidth;

                gestureElement.classList.add(
                    "gesture-transition"
                );
            }

            gestureElement.classList.toggle(
                "gesture-active",
                currentGesture !== "None"
            );

            gestureElement.textContent =
                currentGesture;
        }


        /* -----------------------------------------
           LAST ACTION
        ----------------------------------------- */

        const lastActionElement =
            document.getElementById("last-action");

        if (lastActionElement) {

            const newAction =
                data.last_action ?? "None";

            if (
                lastActionElement.textContent !== newAction &&
                newAction !== "None"
            ) {

                lastActionElement.classList.remove(
                    "value-update"
                );

                void lastActionElement.offsetWidth;

                lastActionElement.classList.add(
                    "value-update"
                );

            }

            lastActionElement.textContent =
                newAction;

        }


        /* -----------------------------------------
           FINGER COUNT
        ----------------------------------------- */

        const fingerCountElement =
            document.getElementById("finger-count");

        if (fingerCountElement) {

            const newFingerCount =
                data.finger_count ?? 0;

            if (
                fingerCountElement.textContent !==
                String(newFingerCount)
            ) {

                fingerCountElement.classList.remove(
                    "value-update"
                );

                void fingerCountElement.offsetWidth;

                fingerCountElement.classList.add(
                    "value-update"
                );

            }

            fingerCountElement.textContent =
                newFingerCount;

        }


        /* -----------------------------------------
           ACTION CARD FEEDBACK
        ----------------------------------------- */

        const actionCards =
            document.querySelectorAll(".action-card");

        const currentAction =
            data.last_action ?? "None";

        if (
            currentAction !== "None" &&
            currentAction !== previousAction
        ) {

            /*
             * Convert backend action names to the
             * exact card names used in the HTML.
             *
             * Resume      -> RESUMED
             * Pause       -> PAUSED
             * Cursor      -> CURSOR / CURSOR CONTROL
             */

            let cardActionName =
                currentAction.trim().toUpperCase();

            if (cardActionName === "RESUMED") {
                cardActionName = "RESUME";
            }

            if (cardActionName === "PAUSED") {
                cardActionName = "PAUSE";
            }

            if (
                cardActionName === "CURSOR" ||
                cardActionName === "MOVE CURSOR" ||
                cardActionName === "MOUSE MOVE" ||
                cardActionName === "CURSOR_CONTROL" ||
                cardActionName === "MOVE_CURSOR"
            ) {
                cardActionName = "CURSOR CONTROL";
            }


            actionCards.forEach(card => {

                const actionName =
                    card.querySelector("h3");

                if (!actionName) {
                    return;
                }

                const htmlActionName =
                    actionName.textContent
                        .trim()
                        .toUpperCase();


                if (
                    htmlActionName === cardActionName
                ) {

                    card.classList.add(
                        "action-triggered"
                    );

                    setTimeout(() => {

                        card.classList.remove(
                            "action-triggered"
                        );

                    }, 450);

                }

            });

        }

        previousAction = currentAction;


        /* -----------------------------------------
           ACTION CONFIRMATION
        ----------------------------------------- */

        const actionConfirmationElement =
            document.getElementById("action-confirmation");

        if (actionConfirmationElement) {

            const action =
                data.last_action ?? "None";


            if (
                action !== "None" &&
                action !== "PAUSED" &&
                action !== "RESUMED"
            ) {

                actionConfirmationElement.textContent =
                    "ACTION: " + action;

            } else {

                actionConfirmationElement.textContent =
                    "None";

            }

        }

    }

    catch (error) {

        console.error(
            "GESTURE AI:",
            error
        );

    }

}


/* =========================================================
   START LIVE UPDATES
========================================================= */

let updateInProgress = false;

async function safeUpdateGestureData() {
    if (updateInProgress) {
        return;
    }

    updateInProgress = true;

    try {
        await updateGestureData();
    } finally {
        updateInProgress = false;
    }
}

safeUpdateGestureData();

setInterval(
    safeUpdateGestureData,
    300
);



/* =========================================================
   WEBCAM ENABLE / DISABLE
   Camera-only overlay and upload performance controls.
========================================================= */
const cameraToggle = document.getElementById("camera-toggle");
const cameraFeed = document.getElementById("camera-feed");
const cameraDisabled = document.getElementById("camera-disabled");
const handOverlay = document.getElementById("hand-overlay");
const overlayContext = handOverlay ? handOverlay.getContext("2d") : null;
let cameraEnabled = false, cameraStream = null, cameraToggleInProgress = false;
let frameTimer = null, frameUploadInProgress = false;
let handBusy = false;
const frameCanvas = document.createElement("canvas");
const frameContext = frameCanvas.getContext("2d");
const browserHands = new Hands({locateFile: f => `https://cdn.jsdelivr.net/npm/@mediapipe/hands/${f}`});
browserHands.setOptions({maxNumHands:1, modelComplexity:0, minDetectionConfidence:.6, minTrackingConfidence:.6});
browserHands.onResults(r => {
    if (!overlayContext || !handOverlay) return;

    const w = cameraFeed.videoWidth || 640;
    const h = cameraFeed.videoHeight || 480;

    handOverlay.width = w;
    handOverlay.height = h;

    overlayContext.clearRect(0, 0, w, h);

    const fullHandConnections = [
        [0, 1],
        [1, 2],
        [2, 3],
        [3, 4],

        [0, 5],
        [5, 6],
        [6, 7],
        [7, 8],

        [5, 9],
        [9, 10],
        [10, 11],
        [11, 12],

        [9, 13],
        [13, 14],
        [14, 15],
        [15, 16],

        [13, 17],
        [17, 18],
        [18, 19],
        [19, 20],

        [0, 17]
    ];

    (r.multiHandLandmarks || []).forEach(points => {

        /* FULL WHITE HAND STRUCTURE */
        drawConnectors(
            overlayContext,
            points,
            fullHandConnections,
            {
                color: '#FFFFFF',
                lineWidth: 3
            }
        );

        /* RED LANDMARK POINTS */
        drawLandmarks(
            overlayContext,
            points,
            {
                color: '#FF0000',
                lineWidth: 1,
                radius: 4
            }
        );

    });
});
function stopCameraFrameUpload() {
    if (frameTimer !== null) { clearInterval(frameTimer); frameTimer = null; }
    if (overlayContext && handOverlay) overlayContext.clearRect(0,0,handOverlay.width,handOverlay.height);
}
async function uploadCameraFrame() {
    if (!cameraEnabled || !cameraFeed.videoWidth || frameUploadInProgress) return;
    frameUploadInProgress = true;
    try {
        frameCanvas.width = 320; frameCanvas.height = 240;
        frameContext.drawImage(cameraFeed,0,0,320,240);
        const blob = await new Promise(resolve => frameCanvas.toBlob(resolve,'image/jpeg',.45));
        if (blob && cameraEnabled) await fetch('/camera_frame',{method:'POST',body:blob,cache:'no-store',headers:{'Content-Type':'image/jpeg'}});
    } catch (e) { console.error('Camera frame error:',e); }
    finally { frameUploadInProgress = false; }
}
async function processHandOverlay() {
    if (!cameraEnabled || !cameraFeed.videoWidth || handBusy) return;
    handBusy = true;
    try { await browserHands.send({image:cameraFeed}); }
    catch (e) { console.error('Hand overlay error:',e); }
    finally { handBusy = false; }
}
function startCameraFrameUpload() {
    stopCameraFrameUpload();
    // Python now processes uploaded frames in a background worker.
    frameTimer = setInterval(() => { uploadCameraFrame(); processHandOverlay(); }, 150);
}
if (cameraToggle) cameraToggle.addEventListener('click', async function() {
    if (cameraToggleInProgress) return;
    cameraToggleInProgress = true; cameraToggle.disabled = true;
    try {
        if (!cameraEnabled) {
            cameraStream = await navigator.mediaDevices.getUserMedia({video:{width:{ideal:640},height:{ideal:480},frameRate:{ideal:30,max:30}},audio:false});
            cameraFeed.srcObject = cameraStream;
            cameraFeed.style.setProperty('transform','scaleX(-1)','important');
            cameraFeed.style.display='block'; cameraDisabled.style.display='none'; await cameraFeed.play();
            const r = await fetch('/toggle_camera', {
                method: 'POST',
                cache: 'no-store',
                headers: {
                    'Content-Type': 'application/json'
                },
                body: JSON.stringify({
                    enabled: true
                })
            });
const d = await r.json();
            if (!r.ok || d.success === false) throw new Error(d.error || 'Unable to enable camera processing');
            cameraEnabled = true; cameraToggle.textContent='Disable Webcam'; startCameraFrameUpload();
        } else {
            cameraEnabled = false; stopCameraFrameUpload();
            if (cameraStream) { cameraStream.getTracks().forEach(t => t.stop()); cameraStream=null; }
            cameraFeed.pause(); cameraFeed.srcObject=null; cameraFeed.style.setProperty('transform','scaleX(-1)','important');
            cameraFeed.style.display='none'; cameraDisabled.style.display='flex';
            await fetch('/toggle_camera', {
                method: 'POST',
                cache: 'no-store',
                headers: {
                    'Content-Type': 'application/json'
                },
                body: JSON.stringify({
                    enabled: false
                })
             });
cameraToggle.textContent = 'Enable Webcam';
        }
    } catch (e) {
        console.error('Camera request error:',e); cameraEnabled=false; stopCameraFrameUpload();
        if (cameraStream) { cameraStream.getTracks().forEach(t => t.stop()); cameraStream=null; }
        cameraFeed.srcObject=null; cameraFeed.style.display='none'; cameraDisabled.style.display='flex'; cameraToggle.textContent='Enable Webcam';
    } finally { cameraToggleInProgress=false; cameraToggle.disabled=false; }
});
