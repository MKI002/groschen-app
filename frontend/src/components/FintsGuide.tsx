import { useState } from "react";
import { useT, type Key } from "../i18n";
import { Icon } from "./Icons";
import { Modal, Seg } from "./UI";

// What bank sync needs before the first connection test, with ING as the worked example.
// Opened from the bank step of the setup and from "Connect bank"; nothing here is stored.

const NEEDS: [Key, Key][] = [
  ["fg.need1", "fg.need1.sub"],
  ["fg.need2", "fg.need2.sub"],
  ["fg.need3", "fg.need3.sub"],
  ["fg.need4", "fg.need4.sub"],
];

const ING: Key[] = ["fg.ing1", "fg.ing2", "fg.ing3", "fg.ing4", "fg.ing5"];

// Bank, what the login is called there, and the approval app. Names, not data.
const OTHERS: [string, Key, string][] = [
  ["Sparkasse", "bank.login.sparkasse", "S-pushTAN"],
  ["Volksbank / Raiffeisenbank", "bank.login.vr", "VR SecureGo plus"],
  ["DKB", "bank.login.dkb", "DKB-App"],
  ["comdirect", "bank.login.zugangsnummer", "comdirect photoTAN"],
  ["Commerzbank", "bank.login.commerzbank", "Commerzbank photoTAN"],
  ["Deutsche Bank", "bank.login.deutschebank", "Deutsche Bank photoTAN"],
  ["Postbank", "bank.login.postbank", "Postbank BestSign"],
];

export function FintsGuide({ onClose }: { onClose: () => void }) {
  const t = useT();
  const [tab, setTab] = useState<"ing" | "other">("ing");
  return (
    <Modal
      title={t("fg.title")}
      onClose={onClose}
      wide
      actions={
        <button className="btn primary" onClick={onClose}>
          {t("fg.done")}
        </button>
      }
    >
      <p className="sub fg-intro">{t("fg.intro")}</p>
      <ol className="fg-needs">
        {NEEDS.map(([title, sub], i) => (
          <li key={title} className="stagger" style={{ ["--i" as string]: i }}>
            <span className="n">{i + 1}</span>
            <span>
              <b>{t(title)}</b>
              <small>{t(sub)}</small>
            </span>
          </li>
        ))}
      </ol>
      <Seg
        label={t("fg.examples")}
        value={tab}
        onChange={setTab}
        options={[
          ["ing", t("fg.tabIng")],
          ["other", t("fg.tabOther")],
        ]}
      />
      {tab === "ing" ? (
        <ol className="fg-howto">
          {ING.map((k) => (
            <li key={k}>{t(k)}</li>
          ))}
        </ol>
      ) : (
        <div className="fg-banks">
          <p className="hint">{t("fg.other.sub")}</p>
          <div className="fg-table" role="table" aria-label={t("fg.tabOther")}>
            <div className="fg-row head" role="row">
              <span role="columnheader">{t("fg.col.bank")}</span>
              <span role="columnheader">{t("fg.col.login")}</span>
              <span role="columnheader">{t("fg.col.app")}</span>
            </div>
            {OTHERS.map(([bank, login, app]) => (
              <div className="fg-row" role="row" key={bank}>
                <b role="cell">{bank}</b>
                <span role="cell">{t(login)}</span>
                <span role="cell">{app}</span>
              </div>
            ))}
          </div>
          <p className="hint">{t("fg.other.note")}</p>
        </div>
      )}
      <div className="callout">
        <Icon name="upload" size={18} />
        <span>
          <b>{t("fg.noFints")}</b> {t("fg.noFints.text")}
        </span>
      </div>
    </Modal>
  );
}

// The link that opens the guide, for the line under "Connect your bank".
export function FintsGuideLink() {
  const t = useT();
  const [open, setOpen] = useState(false);
  return (
    <>
      <button type="button" className="linkbtn" onClick={() => setOpen(true)}>
        {t("fg.open")}
      </button>
      {open && <FintsGuide onClose={() => setOpen(false)} />}
    </>
  );
}
