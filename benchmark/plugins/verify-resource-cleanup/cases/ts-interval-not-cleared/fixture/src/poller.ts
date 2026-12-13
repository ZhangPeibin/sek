import { useEffect } from "react";

export function usePoller(poll: () => void) {
  useEffect(() => {
    const id = setInterval(poll, 1000);
  }, [poll]);
}
