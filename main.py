import sys

from PySide6.QtWidgets import QApplication

from ui.dashboard import Dashboard


def main():
    app = QApplication(sys.argv)
    window = Dashboard()
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
    import cv2
import time
from vision.face_detector import FaceDetector

cap = cv2.VideoCapture(0)
face_detector = FaceDetector()
prev_time = time.time()

while True:
    ret, frame = cap.read()
    if not ret:
        break

    results = face_detector.detect(frame)

    if results.detections:
        h, w, _ = frame.shape
        for detection in results.detections:
            bbox = detection.location_data.relative_bounding_box
            x = int(bbox.xmin * w)
            y = int(bbox.ymin * h)
            width = int(bbox.width * w)
            height = int(bbox.height * h)
            cv2.rectangle(
                frame,
                (x, y),
                (x + width, y + height),
                (0, 255, 0),
                2
            )

            # --- Eyeball detection/markers ---
            keypoints = detection.location_data.relative_keypoints
            # index 0 = right eye, index 1 = left eye (mediapipe's keypoint order)
            right_eye = keypoints[0]
            left_eye = keypoints[1]

            for eye in (right_eye, left_eye):
                ex = int(eye.x * w)
                ey = int(eye.y * h)
                cv2.circle(frame, (ex, ey), 5, (0, 0, 255), -1)  # filled red dot
                cv2.circle(frame, (ex, ey), 10, (0, 255, 255), 2)  # yellow ring

    current_time = time.time()
    fps = 1 / (current_time - prev_time)
    prev_time = current_time
    cv2.putText(
        frame,
        f"FPS: {int(fps)}",
        (20, 40),
        cv2.FONT_HERSHEY_SIMPLEX,
        1,
        (0, 255, 0),
        2
    )

    cv2.imshow("FaceSense AI", frame)
    if cv2.waitKey(1) & 0xFF == ord("q"):
        break

cap.release()
cv2.destroyAllWindows()