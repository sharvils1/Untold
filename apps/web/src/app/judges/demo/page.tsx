import { redirect } from "next/navigation";

/** The public demo has no page of its own: its front door is the curated discoveries. */
export default function DemoIndexPage() {
  redirect("/judges/demo/discover");
}
