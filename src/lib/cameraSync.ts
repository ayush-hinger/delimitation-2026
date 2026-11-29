import type { Map as MlMap } from "maplibre-gl";

/** Shared camera so the "today" and "projected" maps pan and zoom together. */
export interface CameraSync {
  maps: Set<MlMap>;
  moving: boolean;
}

export const createCameraSync = (): CameraSync => ({ maps: new Set(), moving: false });
