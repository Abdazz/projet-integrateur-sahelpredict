import type { ReactNode } from "react";
import { CoquilleApplication } from "@/components/coquille/CoquilleApplication";

export default function MiseEnPageApplication({ children }: { children: ReactNode }) {
  return <CoquilleApplication>{children}</CoquilleApplication>;
}
