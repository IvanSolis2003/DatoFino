import { ImageResponse } from "next/og";

export const size = { width: 180, height: 180 };
export const contentType = "image/png";

export default function Icono() {
  return new ImageResponse(
    (
      <div style={{ display: "flex", width: "100%", height: "100%", background: "#0b6b53" }}>
        <svg width="180" height="180" viewBox="0 0 32 32">
          <path d="M9 8h7a8 8 0 0 1 0 16H9V8zm4 4v8h3a4 4 0 0 0 0-8h-3z" fill="#fff" />
        </svg>
      </div>
    ),
    size,
  );
}
