import { useEffect, useState } from "react";
import { apiClient } from "../services/apiClient";

/** Renders an image from an authenticated API path using Axios blob + ObjectURL. */
export function AuthImage({
  apiPath,
  alt,
  className,
}: {
  apiPath: string;
  alt: string;
  className?: string;
}) {
  const [src, setSrc] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    let objectUrl: string | null = null;

    // Strip leading /api/v1 if already configured as apiClient baseURL
    const relativePath = apiPath.startsWith("/api/v1") ? apiPath.slice(7) : apiPath;

    apiClient
      .get(relativePath, { responseType: "blob" })
      .then((res) => {
        if (!active) return;
        objectUrl = URL.createObjectURL(res.data);
        setSrc(objectUrl);
      })
      .catch(() => {
        if (active) setSrc(null);
      });

    return () => {
      active = false;
      if (objectUrl) URL.revokeObjectURL(objectUrl);
    };
  }, [apiPath]);

  if (!src) return null;
  return <img src={src} alt={alt} className={className} />;
}
