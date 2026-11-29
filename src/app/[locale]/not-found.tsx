import { useTranslations } from "next-intl";
import { Link } from "@/i18n/navigation";

export default function NotFound() {
  const t = useTranslations();
  return (
    <section className="block">
      <div className="wrap">
        <h1>{t("notFound")}</h1>
        <Link className="back" href="/">{t("backHome")}</Link>
      </div>
    </section>
  );
}
