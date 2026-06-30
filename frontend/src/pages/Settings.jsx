import React from "react";
import PageHeader from "@/components/PageHeader";
import { ProfileCard } from "@/components/settings/ProfileCard";
import { BrandingCard } from "@/components/settings/BrandingCard";
import { NotificationsCard } from "@/components/settings/NotificationsCard";
import { SubscriptionCard } from "@/components/settings/SubscriptionCard";
import { IdentityCard, NonCustodialCard } from "@/components/settings/IdentityCards";
import { DangerZoneCard } from "@/components/settings/DangerZoneCard";

const Settings = () => (
  <div data-testid="settings-page">
    <PageHeader
      overline="Account"
      title="Settings"
      description="Manage your profile, currency defaults, and KYC."
    />

    <div className="p-4 md:p-8 grid md:grid-cols-12 gap-8">
      <div className="md:col-span-7 space-y-8">
        <ProfileCard />
        <BrandingCard />
        <NotificationsCard />
      </div>

      <section className="md:col-span-5 space-y-6">
        <IdentityCard />
        <SubscriptionCard />
        <NonCustodialCard />
        <DangerZoneCard />
      </section>
    </div>
  </div>
);

export default Settings;
