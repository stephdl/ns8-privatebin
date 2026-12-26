<!--
  Copyright (C) 2026 Nethesis S.r.l.
  SPDX-License-Identifier: GPL-3.0-or-later
-->
<template>
  <cv-grid fullWidth>
    <cv-row>
      <cv-column class="page-title">
        <h2>{{ $t("settings.title") }}</h2>
      </cv-column>
    </cv-row>
    <cv-row v-if="error.getConfiguration">
      <cv-column>
        <NsInlineNotification
          kind="error"
          :title="$t('action.get-configuration')"
          :description="error.getConfiguration"
          :showCloseButton="false"
        />
      </cv-column>
    </cv-row>
    <cv-row v-if="error.getStatus">
      <cv-column>
        <NsInlineNotification
          kind="error"
          :title="$t('action.get-status')"
          :description="error.getStatus"
          :showCloseButton="false"
        />
      </cv-column>
    </cv-row>
    <cv-row v-if="isRouteMissing">
      <cv-column>
        <NsInlineNotification
          kind="warning"
          :title="$t('settings.no_route_title')"
          :description="$t('settings.no_route_description')"
          :showCloseButton="false"
        />
      </cv-column>
    </cv-row>
    <cv-row>
      <cv-column>
        <cv-form
          @submit.prevent="configureModule"
          @mousedown.capture="markPointerPress"
          @focusin="keepFocusClear"
          :class="['settings-form', { 'save-failed': error.configureModule }]"
        >
          <cv-tile light class="settings-section">
            <div class="section-intro">
              <h3>{{ $t("settings.web_access") }}</h3>
              <p>{{ $t("settings.web_access_description") }}</p>
            </div>
            <div class="section-body">
              <NsTextInput
                :label="$t('settings.privatebin_fqdn')"
                placeholder="privatebin.example.org"
                v-model.trim="host"
                class="mg-bottom maxwidth"
                :invalid-message="$t(error.host)"
                :disabled="isFormLocked"
                ref="host"
              />
              <NsToggle
                value="letsEncrypt"
                :label="core.$t('apps_lets_encrypt.request_https_certificate')"
                v-model="isLetsEncryptEnabled"
                :disabled="isFormLocked"
                class="mg-bottom"
              >
                <template #tooltip>
                  <div class="mg-bottom-sm">
                    {{ core.$t("apps_lets_encrypt.lets_encrypt_tips") }}
                  </div>
                  <div class="mg-bottom-sm">
                    <cv-link @click="goToCertificates">
                      {{ core.$t("apps_lets_encrypt.go_to_tls_certificates") }}
                    </cv-link>
                  </div>
                </template>
                <template slot="text-left">{{
                  $t("settings.disabled")
                }}</template>
                <template slot="text-right">{{
                  $t("settings.enabled")
                }}</template>
              </NsToggle>
              <NsInlineNotification
                v-if="isLetsEncryptCurrentlyEnabled && !isLetsEncryptEnabled"
                kind="warning"
                :title="
                  core.$t('apps_lets_encrypt.lets_encrypt_disabled_warning')
                "
                :description="
                  core.$t(
                    'apps_lets_encrypt.lets_encrypt_disabled_warning_description',
                    {
                      node: status.node_ui_name
                        ? status.node_ui_name
                        : status.node,
                    }
                  )
                "
                :showCloseButton="false"
                class="maxwidth"
              />
              <NsInlineNotification
                v-if="isCertificateRefused"
                kind="error"
                :title="core.$t('apps_lets_encrypt.cannot_obtain_certificate')"
                :showCloseButton="false"
                class="maxwidth"
                ref="certificateError"
              >
                <template #description>
                  <div class="flex flex-col gap-2">
                    <div
                      v-for="(detail, index) in validationErrorDetails"
                      :key="index"
                    >
                      {{ detail }}
                    </div>
                  </div>
                </template>
              </NsInlineNotification>
            </div>
          </cv-tile>
          <cv-tile light class="settings-section">
            <div class="section-intro">
              <h3>{{ $t("settings.document_creation") }}</h3>
              <p>{{ $t("settings.document_creation_description") }}</p>
            </div>
            <div class="section-body">
              <div class="mg-bottom maxwidth">
                <NsToggle
                  value="privateCreators"
                  :label="$t('settings.private_creators')"
                  v-model="isPrivateCreators"
                  :disabled="isFormLocked"
                >
                  <template slot="text-left">{{
                    $t("settings.disabled")
                  }}</template>
                  <template slot="text-right">{{
                    $t("settings.enabled")
                  }}</template>
                </NsToggle>
                <div class="bx--form__helper-text">
                  {{ $t("settings.private_creators_helper") }}
                </div>
              </div>
              <div class="mg-bottom maxwidth">
                <NsToggle
                  value="ldapEnabled"
                  :label="$t('settings.ldap_login')"
                  v-model="isLdapEnabled"
                  :disabled="isFormLocked"
                >
                  <template slot="text-left">{{
                    $t("settings.disabled")
                  }}</template>
                  <template slot="text-right">{{
                    $t("settings.enabled")
                  }}</template>
                </NsToggle>
                <div class="bx--form__helper-text">
                  {{ $t("settings.ldap_login_helper") }}
                </div>
              </div>
              <template v-if="isLdapEnabled">
                <NsInlineNotification
                  v-if="isNoDomain"
                  kind="warning"
                  :title="$t('settings.no_domain_title')"
                  :description="$t('settings.no_domain_description')"
                  :actionLabel="$t('settings.go_to_domains')"
                  @action="goToDomains"
                  :showCloseButton="false"
                  class="maxwidth"
                  ref="noDomain"
                />
                <template v-else>
                  <NsInlineNotification
                    v-if="isDomainGone"
                    kind="warning"
                    :title="$t('settings.ldap_domain_gone_title')"
                    :description="
                      $t('settings.ldap_domain_gone_description', {
                        domain: ldapDomain,
                      })
                    "
                    :showCloseButton="false"
                    class="maxwidth"
                  />
                  <!-- NsComboBox keeps its first options: rebuild it when the domain list changes -->
                  <NsComboBox
                    :key="ldapDomainList.join(',')"
                    v-model="ldapDomain"
                    :options="domainOptions"
                    :title="$t('settings.ldap_domain')"
                    :label="$t('settings.choose_ldap_domain')"
                    :helper-text="$t('settings.ldap_domain_helper')"
                    :invalid-message="$t(error.ldap_domain)"
                    :disabled="isFormLocked"
                    auto-filter
                    auto-highlight
                    class="mg-bottom maxwidth"
                    ref="ldap_domain"
                  />
                </template>
              </template>
              <div v-if="isDelayShown" class="mg-bottom maxwidth">
                <NsSlider
                  v-model="rateLimit"
                  :label="$t('settings.rate_limit')"
                  min="10"
                  max="300"
                  step="5"
                  stepMultiplier="6"
                  minLabel=""
                  maxLabel=""
                  :unitLabel="$t('settings.seconds')"
                  :invalidMessage="$t(error.rate_limit)"
                  :disabled="isFormLocked"
                  ref="rate_limit"
                />
                <div class="bx--form__helper-text">
                  {{ $t("settings.rate_limit_helper") }}
                </div>
              </div>
              <NsInlineNotification
                v-if="accessRule"
                :kind="accessRule === 'public' ? 'warning' : 'info'"
                :title="$t(`settings.creation_${accessRule}_title`)"
                :description="$t(`settings.creation_${accessRule}_description`)"
                :showCloseButton="false"
                class="maxwidth"
              />
            </div>
          </cv-tile>
          <cv-tile light class="settings-section">
            <div class="section-intro">
              <h3>{{ $t("settings.limits") }}</h3>
              <p>{{ $t("settings.limits_description") }}</p>
            </div>
            <div class="section-body">
              <NsComboBox
                v-model="expireDefault"
                :title="$t('settings.expire_default')"
                :label="$t('settings.choose_expiration')"
                :options="expireOptions"
                :invalid-message="$t(error.expire_default)"
                :disabled="isFormLocked"
                class="mg-bottom maxwidth"
                ref="expire_default"
              />
              <NsComboBox
                v-model="expireMax"
                :title="$t('settings.expire_max')"
                :label="$t('settings.choose_expiration')"
                :options="expireOptions"
                :helper-text="$t('settings.expire_max_helper')"
                :invalid-message="$t(error.expire_max)"
                :disabled="isFormLocked"
                class="mg-bottom maxwidth"
                ref="expire_max"
              />
              <div class="mg-bottom maxwidth">
                <NsSlider
                  v-model="sizeLimit"
                  :label="$t('settings.size_limit')"
                  min="1"
                  max="50"
                  step="1"
                  stepMultiplier="5"
                  minLabel=""
                  maxLabel=""
                  :unitLabel="$t('settings.mib')"
                  :invalidMessage="$t(error.size_limit)"
                  :disabled="isFormLocked"
                  ref="size_limit"
                />
                <div class="bx--form__helper-text">
                  {{ $t("settings.size_limit_helper") }}
                </div>
              </div>
            </div>
          </cv-tile>
          <cv-tile light class="settings-section">
            <div class="section-intro">
              <h3>{{ $t("settings.editor_options") }}</h3>
              <p>{{ $t("settings.editor_options_description") }}</p>
            </div>
            <div class="section-body">
              <div class="mg-bottom maxwidth">
                <NsToggle
                  value="fileUpload"
                  :label="$t('settings.file_upload')"
                  v-model="isFileUploadEnabled"
                  :disabled="isFormLocked"
                >
                  <template slot="text-left">{{
                    $t("settings.disabled")
                  }}</template>
                  <template slot="text-right">{{
                    $t("settings.enabled")
                  }}</template>
                </NsToggle>
                <div class="bx--form__helper-text">
                  {{ $t("settings.file_upload_helper") }}
                </div>
              </div>
              <div class="mg-bottom maxwidth">
                <NsToggle
                  value="burnAfterReading"
                  :label="$t('settings.burn_after_reading_selected')"
                  v-model="isBurnAfterReadingSelected"
                  :disabled="isFormLocked"
                >
                  <template slot="text-left">{{
                    $t("settings.disabled")
                  }}</template>
                  <template slot="text-right">{{
                    $t("settings.enabled")
                  }}</template>
                </NsToggle>
                <div class="bx--form__helper-text">
                  {{ $t("settings.burn_after_reading_selected_helper") }}
                </div>
              </div>
              <div class="mg-bottom maxwidth">
                <NsToggle
                  value="openDiscussion"
                  :label="$t('settings.open_discussion')"
                  v-model="isOpenDiscussion"
                  :disabled="isFormLocked"
                >
                  <template slot="text-left">{{
                    $t("settings.disabled")
                  }}</template>
                  <template slot="text-right">{{
                    $t("settings.enabled")
                  }}</template>
                </NsToggle>
              </div>
              <div class="mg-bottom maxwidth">
                <NsToggle
                  value="qrcode"
                  :label="$t('settings.qrcode')"
                  v-model="isQrcodeEnabled"
                  :disabled="isFormLocked"
                >
                  <template slot="text-left">{{
                    $t("settings.disabled")
                  }}</template>
                  <template slot="text-right">{{
                    $t("settings.enabled")
                  }}</template>
                </NsToggle>
              </div>
            </div>
          </cv-tile>
          <cv-tile light class="settings-section">
            <div class="section-intro">
              <h3>{{ $t("settings.branding") }}</h3>
              <p>{{ $t("settings.branding_description") }}</p>
            </div>
            <div class="section-body">
              <NsTextInput
                :label="$t('settings.name')"
                placeholder="PrivateBin"
                v-model.trim="name"
                :helper-text="$t('settings.name_helper')"
                :invalid-message="$t(error.name)"
                :disabled="isFormLocked"
                class="mg-bottom maxwidth"
                ref="name"
              />
              <div class="mg-bottom maxwidth">
                <div class="bx--label">{{ $t("settings.logo") }}</div>
                <div class="logo-row mg-bottom-sm">
                  <img
                    v-if="logoPreview"
                    :src="logoPreview"
                    class="logo-preview"
                    alt=""
                  />
                  <span v-else class="logo-status">{{
                    isLogoSet && !isLogoReset
                      ? $t("settings.logo_custom")
                      : $t("settings.logo_original")
                  }}</span>
                  <NsButton
                    v-if="(isLogoSet && !isLogoReset) || logoData"
                    type="button"
                    kind="tertiary"
                    size="small"
                    :icon="Reset20"
                    :disabled="isFormLocked"
                    @click="resetLogo"
                    >{{ $t("settings.logo_reset") }}</NsButton
                  >
                </div>
                <cv-file-uploader
                  :key="logoUploaderKey"
                  kind="button"
                  :buttonLabel="$t('settings.logo_choose')"
                  :helperText="$t('settings.logo_helper')"
                  accept=".png,.jpg,.jpeg,image/png,image/jpeg"
                  :multiple="false"
                  :removable="false"
                  :disabled="isFormLocked"
                  @change="onLogoChange"
                  ref="logo"
                />
                <div v-if="error.logo" class="logo-error">
                  {{ $t(error.logo) }}
                </div>
              </div>
              <cv-text-area
                :label="$t('settings.notice')"
                v-model.trim="notice"
                :helper-text="$t('settings.notice_helper')"
                :invalid-message="$t(error.notice)"
                :disabled="isFormLocked"
                class="mg-bottom maxwidth"
                ref="notice"
              />
              <cv-text-area
                :label="$t('settings.info')"
                v-model.trim="info"
                :helper-text="$t('settings.info_helper')"
                :invalid-message="$t(error.info)"
                :disabled="isFormLocked"
                class="mg-bottom maxwidth"
                ref="info"
              />
            </div>
          </cv-tile>
          <cv-tile light class="settings-section">
            <div class="section-intro">
              <h3>{{ $t("settings.languages") }}</h3>
              <p>{{ $t("settings.languages_description") }}</p>
            </div>
            <div class="section-body">
              <NsComboBox
                v-model="languageDefault"
                :title="$t('settings.language_default')"
                :label="$t('settings.choose_language')"
                :options="languageOptions"
                :autoFilter="true"
                :autoHighlight="true"
                :helper-text="$t('settings.language_default_helper')"
                :invalid-message="$t(error.language_default)"
                :disabled="isFormLocked"
                class="mg-bottom maxwidth"
                ref="language_default"
              />
              <div class="mg-bottom maxwidth">
                <NsToggle
                  value="languageSelection"
                  :label="$t('settings.language_selection')"
                  v-model="isLanguageSelectionEnabled"
                  :disabled="isFormLocked"
                >
                  <template slot="text-left">{{
                    $t("settings.disabled")
                  }}</template>
                  <template slot="text-right">{{
                    $t("settings.enabled")
                  }}</template>
                </NsToggle>
                <div class="bx--form__helper-text">
                  {{ $t("settings.language_selection_helper") }}
                </div>
              </div>
            </div>
          </cv-tile>
          <div ref="saveBar" class="save-bar">
            <NsInlineNotification
              v-if="error.configureModule"
              kind="error"
              :title="$t('action.configure-module')"
              :description="error.configureModule"
              :showCloseButton="false"
              class="save-error"
            />
            <NsButton
              kind="primary"
              :icon="Save20"
              :loading="loading.configureModule"
              :disabled="isFormLocked"
              >{{ $t("settings.save") }}</NsButton
            >
          </div>
        </cv-form>
      </cv-column>
    </cv-row>
  </cv-grid>
</template>

<script>
import to from "await-to-js";
import { mapState } from "vuex";
import Reset20 from "@carbon/icons-vue/es/reset/20";
import {
  QueryParamService,
  UtilService,
  TaskService,
  IconService,
  PageTitleService,
} from "@nethserver/ns8-ui-lib";

const EXPIRE_VALUES = [
  "5min",
  "10min",
  "1hour",
  "1day",
  "1week",
  "1month",
  "1year",
  "never",
];

// PrivateBin 2.1 translations, labels in their own language
const LANGUAGES = {
  ar: "العربية",
  bg: "български език",
  ca: "català",
  co: "corsu",
  cs: "čeština",
  de: "Deutsch",
  el: "ελληνικά",
  en: "English",
  es: "español",
  et: "eesti",
  fa: "فارسی",
  fi: "suomi",
  fr: "français",
  he: "עברית",
  hi: "हिन्दी",
  hu: "magyar",
  id: "bahasa Indonesia",
  it: "italiano",
  ja: "日本語",
  jbo: "jbobau",
  ko: "한국어",
  ku: "Kurdî",
  la: "lingua latina",
  lt: "lietuvių kalba",
  nl: "Nederlands",
  no: "Norsk",
  oc: "occitan",
  pl: "polski",
  pt: "português",
  ro: "limba română",
  ru: "Русский",
  sk: "slovenčina",
  sl: "slovenščina",
  sv: "svenska",
  th: "ไทย",
  tr: "Türkçe",
  uk: "українська мова",
  zh: "中文",
  "zh-tw": "繁體中文",
};

const LOGO_MAX_BYTES = 512 * 1024;

// Fields with a place for an error message, in page order
const FIELDS = [
  "host",
  "ldap_domain",
  "rate_limit",
  "expire_default",
  "expire_max",
  "size_limit",
  "name",
  "logo",
  "notice",
  "info",
  "language_default",
];

export default {
  name: "Settings",
  mixins: [
    TaskService,
    IconService,
    UtilService,
    QueryParamService,
    PageTitleService,
  ],
  pageTitle() {
    return this.$t("settings.title") + " - " + this.appName;
  },
  data() {
    return {
      q: {
        page: "settings",
      },
      Reset20,
      status: {},
      validationErrorDetails: [],
      isCertificateRefused: false,
      pointerPress: false,
      urlCheckInterval: null,
      host: "",
      configuredHost: "",
      isLetsEncryptEnabled: false,
      isLetsEncryptCurrentlyEnabled: false,
      isRouteConfigured: true,
      name: "",
      notice: "",
      info: "",
      isLogoSet: false,
      isLogoReset: false,
      logoData: "",
      logoPreview: "",
      logoUploaderKey: 0,
      // empty until the configuration loads: NsComboBox shows the label only when the value changes.
      // Its options stay fixed: new options are filtered by the old label and the new value is lost.
      expireDefault: "",
      expireMax: "",
      languageDefault: "",
      isOpenDiscussion: false,
      isBurnAfterReadingSelected: false,
      isQrcodeEnabled: true,
      isFileUploadEnabled: false,
      sizeLimit: "10",
      isLanguageSelectionEnabled: true,
      isPrivateCreators: true,
      rateLimit: "30",
      isLdapEnabled: false,
      ldapDomain: "",
      ldapDomainList: [],
      loading: {
        getConfiguration: false,
        configureModule: false,
        getStatus: false,
      },
      error: {
        getConfiguration: "",
        configureModule: "",
        getStatus: "",
        host: "",
        name: "",
        notice: "",
        info: "",
        logo: "",
        expire_default: "",
        expire_max: "",
        size_limit: "",
        rate_limit: "",
        language_default: "",
        ldap_domain: "",
      },
    };
  },
  computed: {
    // The delay only applies when anyone on the Internet can create without login
    isDelayShown() {
      return !this.isPrivateCreators && !this.isLdapEnabled;
    },
    // A hidden slider may hold a value typed before it was hidden
    rateLimitToSend() {
      const value = parseInt(this.rateLimit, 10);
      if (!this.isDelayShown && !(value >= 10 && value <= 300)) {
        return 30;
      }
      return value;
    },
    ...mapState(["instanceName", "core", "appName"]),
    isFormLocked() {
      // Do not wait for get-status: NsSlider drops a value received while disabled
      return (
        this.loading.getConfiguration ||
        this.loading.configureModule ||
        Boolean(this.error.getConfiguration)
      );
    },
    // Empty while the saved rule is unknown, so a wrong notice never flashes
    accessRule() {
      if (this.loading.getConfiguration || this.error.getConfiguration) {
        return "";
      }
      if (this.isPrivateCreators) {
        return this.isLdapEnabled ? "private_ldap" : "private";
      }
      return this.isLdapEnabled ? "ldap" : "public";
    },
    isNoDomain() {
      return !this.loading.getConfiguration && !this.ldapDomainList.length;
    },
    isDomainGone() {
      return (
        !this.loading.getConfiguration &&
        Boolean(this.ldapDomain) &&
        !this.ldapDomainList.includes(this.ldapDomain)
      );
    },
    isRouteMissing() {
      // a first configuration has no route yet: only a saved host without route means a clone
      return (
        !this.loading.getConfiguration &&
        this.configuredHost &&
        !this.isRouteConfigured
      );
    },
    domainOptions() {
      return this.ldapDomainList.map((domain) => ({
        name: domain,
        label: domain,
        value: domain,
      }));
    },
    expireOptions() {
      return EXPIRE_VALUES.map((value) => ({
        name: value,
        label: this.$t("settings.expire_" + value),
        value,
      }));
    },
    languageOptions() {
      const auto = {
        name: "auto",
        label: this.$t("settings.language_auto"),
        value: "auto",
      };
      const languages = Object.entries(LANGUAGES).map(([value, label]) => ({
        name: value,
        label,
        value,
      }));
      return [auto, ...languages];
    },
  },
  created() {
    this.getConfiguration();
    this.getStatus();
  },
  beforeRouteEnter(to, from, next) {
    next((vm) => {
      vm.watchQueryData(vm);
      vm.urlCheckInterval = vm.initUrlBindingForApp(vm, vm.q.page);
    });
  },
  beforeRouteLeave(to, from, next) {
    clearInterval(this.urlCheckInterval);
    next();
  },
  methods: {
    goToCertificates() {
      this.core.$router.push("/settings/tls-certificates");
    },
    goToDomains() {
      this.core.$router.push("/domains");
    },
    onLogoChange(files) {
      this.error.logo = "";
      const item = files.length ? files[files.length - 1] : null;
      if (!item) {
        return;
      }
      const file = item.file;
      if (!["image/png", "image/jpeg"].includes(file.type)) {
        this.error.logo = "settings.logo_invalid_format";
        return;
      }
      if (file.size > LOGO_MAX_BYTES) {
        this.error.logo = "settings.logo_too_large";
        return;
      }
      const reader = new FileReader();
      reader.onload = () => {
        this.logoPreview = reader.result;
        this.logoData = reader.result.split(",")[1];
        this.isLogoReset = false;
      };
      reader.readAsDataURL(file);
    },
    resetLogo() {
      this.logoData = "";
      this.logoPreview = "";
      this.isLogoReset = this.isLogoSet;
      this.error.logo = "";
      this.logoUploaderKey++;
    },
    markPointerPress() {
      this.pointerPress = true;
      setTimeout(() => {
        this.pointerPress = false;
      }, 0);
    },
    // The browser takes a field under the save bar as visible and does not scroll to it.
    // A press must not scroll: the page would move before the release and the click would be lost
    keepFocusClear(event) {
      const bar = this.$refs.saveBar;
      if (this.pointerPress || !bar || bar.contains(event.target)) {
        return;
      }
      this.showAboveSaveBar(event.target);
    },
    showAboveSaveBar(field) {
      // the whole block of the field, so that its error message shows too
      const block = field.closest(".section-body > *") || field;
      if (
        block.getBoundingClientRect().bottom <=
        this.$refs.saveBar.getBoundingClientRect().top
      ) {
        return;
      }
      // Unlike the focus itself, this honours scroll-margin-bottom
      block.scrollIntoView({ block: "nearest" });
      // A block taller than the free space keeps the field in view
      if (field.getBoundingClientRect().top < 0) {
        field.scrollIntoView({ block: "start" });
      }
    },
    scrollToNotification(ref) {
      this.$nextTick(() => {
        const notification = this.$refs[ref];
        if (notification) {
          notification.$el.scrollIntoView({ block: "nearest" });
        }
      });
    },
    focusFirstError() {
      const field = FIELDS.find((name) => this.error[name]);
      if (!field) {
        return;
      }
      // Not nextTick: some components render their message one update later
      setTimeout(() => {
        const component = this.$refs[field];
        component.focus();
        // an already focused field gets no focus event
        this.showAboveSaveBar(component.$el);
      });
    },
    hasErrorPlace(field) {
      if (field === "rate_limit") {
        return this.isDelayShown;
      }
      if (field === "ldap_domain") {
        return this.isLdapEnabled && !this.isNoDomain;
      }
      return FIELDS.includes(field);
    },
    async getStatus() {
      this.loading.getStatus = true;
      this.error.getStatus = "";
      const taskAction = "get-status";
      const eventId = this.getUuid();
      this.core.$root.$once(
        `${taskAction}-aborted-${eventId}`,
        this.getStatusAborted
      );
      this.core.$root.$once(
        `${taskAction}-completed-${eventId}`,
        this.getStatusCompleted
      );
      const res = await to(
        this.createModuleTaskForApp(this.instanceName, {
          action: taskAction,
          extra: {
            title: this.$t("action." + taskAction),
            isNotificationHidden: true,
            eventId,
          },
        })
      );
      const err = res[0];
      if (err) {
        console.error(`error creating task ${taskAction}`, err);
        this.error.getStatus = this.getErrorMessage(err);
        this.loading.getStatus = false;
        return;
      }
    },
    getStatusAborted(taskResult, taskContext) {
      console.error(`${taskContext.action} aborted`, taskResult);
      this.error.getStatus = this.$t("error.generic_error");
      this.loading.getStatus = false;
    },
    getStatusCompleted(taskContext, taskResult) {
      this.status = taskResult.output;
      this.loading.getStatus = false;
    },
    async getConfiguration() {
      this.loading.getConfiguration = true;
      this.error.getConfiguration = "";
      const taskAction = "get-configuration";
      const eventId = this.getUuid();
      this.core.$root.$once(
        `${taskAction}-aborted-${eventId}`,
        this.getConfigurationAborted
      );
      this.core.$root.$once(
        `${taskAction}-completed-${eventId}`,
        this.getConfigurationCompleted
      );
      const res = await to(
        this.createModuleTaskForApp(this.instanceName, {
          action: taskAction,
          extra: {
            title: this.$t("action." + taskAction),
            isNotificationHidden: true,
            eventId,
          },
        })
      );
      const err = res[0];
      if (err) {
        console.error(`error creating task ${taskAction}`, err);
        this.error.getConfiguration = this.getErrorMessage(err);
        this.loading.getConfiguration = false;
        return;
      }
    },
    getConfigurationAborted(taskResult, taskContext) {
      console.error(`${taskContext.action} aborted`, taskResult);
      this.error.getConfiguration = this.$t("error.generic_error");
      this.loading.getConfiguration = false;
    },
    getConfigurationCompleted(taskContext, taskResult) {
      const config = taskResult.output;
      this.host = config.host;
      this.configuredHost = config.host;
      this.isLetsEncryptEnabled = config.lets_encrypt;
      this.isLetsEncryptCurrentlyEnabled = config.lets_encrypt;
      this.isRouteConfigured = config.route_configured;
      this.name = config.name;
      this.notice = config.notice;
      this.info = config.info;
      this.isLogoSet = config.logo_set;
      this.isLogoReset = false;
      this.logoData = "";
      this.logoPreview = "";
      this.logoUploaderKey++;
      this.expireMax = config.expire_max;
      this.expireDefault = config.expire_default;
      this.languageDefault = config.language_default;
      this.isOpenDiscussion = config.open_discussion;
      this.isBurnAfterReadingSelected = config.burn_after_reading_selected;
      this.isQrcodeEnabled = config.qrcode;
      this.isFileUploadEnabled = config.file_upload;
      this.sizeLimit = String(config.size_limit);
      this.isLanguageSelectionEnabled = config.language_selection;
      this.isPrivateCreators = config.private_creators;
      this.rateLimit = String(config.rate_limit);
      this.ldapDomainList = config.ldap_domain_list;
      this.ldapDomain = config.ldap_domain;
      this.isLdapEnabled = Boolean(config.ldap_domain);

      this.loading.getConfiguration = false;
      if (!config.host) {
        this.focusElement("host");
      }
    },
    validateConfigureModule() {
      this.clearErrors(this);
      this.validationErrorDetails = [];
      this.isCertificateRefused = false;
      let isValidationOk = true;

      const fail = (field, message) => {
        this.error[field] = message;
        isValidationOk = false;
      };

      if (!this.host) {
        fail("host", "common.required");
      }
      const isDomainMissing = this.isLdapEnabled && this.isNoDomain;
      if (this.isLdapEnabled && !isDomainMissing && !this.ldapDomain) {
        fail("ldap_domain", "common.required");
      }
      if (!this.expireMax) {
        fail("expire_max", "common.required");
      }
      if (!this.expireDefault) {
        fail("expire_default", "common.required");
      }
      if (
        this.expireDefault &&
        this.expireMax &&
        EXPIRE_VALUES.indexOf(this.expireDefault) >
          EXPIRE_VALUES.indexOf(this.expireMax)
      ) {
        fail("expire_default", "settings.expire_default_above_max");
      }
      if (!this.languageDefault) {
        fail("language_default", "common.required");
      }

      // the warning comes right after the host in the page
      if (isDomainMissing && !this.error.host) {
        this.scrollToNotification("noDomain");
      } else {
        this.focusFirstError();
      }
      return isValidationOk && !isDomainMissing;
    },
    configureModuleValidationFailed(validationErrors) {
      this.loading.configureModule = false;
      for (const validationError of validationErrors) {
        const { parameter, error, details } = validationError;
        if (error === "newcert_acme_error" || details) {
          this.isCertificateRefused = true;
          this.validationErrorDetails = (details || "")
            .split("\n")
            .filter((detail) => detail.trim() !== "");
          continue;
        }
        let message = "settings." + error;
        if (!this.$te(message)) {
          console.error("validation error without text", validationError);
          message = "error.validation_error";
        }
        if (this.hasErrorPlace(parameter)) {
          this.error[parameter] = message;
        } else {
          this.error.configureModule = this.$t(message);
        }
      }
      if (this.isCertificateRefused) {
        this.scrollToNotification("certificateError");
      } else {
        this.focusFirstError();
      }
    },
    async configureModule() {
      if (!this.validateConfigureModule()) {
        return;
      }

      this.loading.configureModule = true;
      const taskAction = "configure-module";
      const eventId = this.getUuid();
      this.core.$root.$once(
        `${taskAction}-aborted-${eventId}`,
        this.configureModuleAborted
      );
      this.core.$root.$once(
        `${taskAction}-validation-failed-${eventId}`,
        this.configureModuleValidationFailed
      );
      this.core.$root.$once(
        `${taskAction}-completed-${eventId}`,
        this.configureModuleCompleted
      );

      const data = {
        host: this.host,
        lets_encrypt: this.isLetsEncryptEnabled,
        name: this.name,
        notice: this.notice,
        info: this.info,
        expire_default: this.expireDefault,
        expire_max: this.expireMax,
        discussion: true,
        open_discussion: this.isOpenDiscussion,
        burn_after_reading_selected: this.isBurnAfterReadingSelected,
        qrcode: this.isQrcodeEnabled,
        file_upload: this.isFileUploadEnabled,
        size_limit: parseInt(this.sizeLimit, 10),
        language_selection: this.isLanguageSelectionEnabled,
        language_default: this.languageDefault,
        private_creators: this.isPrivateCreators,
        rate_limit: this.rateLimitToSend,
        ldap_domain: this.isLdapEnabled ? this.ldapDomain : "",
      };
      // without the logo key the backend keeps the current logo
      if (this.logoData) {
        data.logo = this.logoData;
      } else if (this.isLogoReset) {
        data.logo = "";
      }

      const res = await to(
        this.createModuleTaskForApp(this.instanceName, {
          action: taskAction,
          data,
          extra: {
            title: this.$t("settings.instance_configuration", {
              instance: this.instanceName,
            }),
            description: this.$t("settings.configuring"),
            eventId,
          },
        })
      );
      const err = res[0];
      if (err) {
        console.error(`error creating task ${taskAction}`, err);
        this.error.configureModule = this.getErrorMessage(err);
        this.loading.configureModule = false;
        return;
      }
    },
    configureModuleAborted(taskResult, taskContext) {
      console.error(`${taskContext.action} aborted`, taskResult);
      this.error.configureModule = this.$t("error.generic_error");
      this.loading.configureModule = false;
    },
    configureModuleCompleted() {
      this.loading.configureModule = false;
      this.getConfiguration();
    },
  },
};
</script>

<style scoped lang="scss">
@import "../styles/carbon-utils";

.mg-bottom {
  margin-bottom: $spacing-06;
}

.mg-bottom-sm {
  margin-bottom: $spacing-03;
}

.maxwidth {
  max-width: 38rem;
}

.settings-section {
  display: flex;
  gap: $spacing-09;
  margin-bottom: $spacing-07;
  padding: $spacing-07;
}

.section-intro {
  // Same width in every tile: a long title wraps instead of widening the column
  flex: 0 0 15rem;
  min-width: 0;
  overflow-wrap: break-word;
  hyphens: auto;

  h3 {
    margin-bottom: $spacing-03;
  }

  p {
    margin-bottom: $spacing-03;
    color: $text-02;
  }
}

.section-body {
  flex: 1 1 0;
  min-width: 0;
}

.logo-row {
  display: flex;
  align-items: center;
  gap: $spacing-05;
}

.logo-preview {
  height: 38px;
}

.logo-error {
  color: $danger-01;
  font-size: 0.75rem;
  margin-top: $spacing-02;
}

// Sticky stops at its parent, so the bar is a direct child of the form
.save-bar {
  position: sticky;
  bottom: 0;
  // over the slider thumbs (3), under the tooltips (6000) and list menus (9100)
  z-index: 10;
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: flex-end;
  gap: $spacing-05;
  padding: $spacing-05 $spacing-07;
  background-color: $ui-02;
  border-top: 1px solid $ui-03;
}

.save-bar .save-error {
  flex: 1 1 20rem;
  max-width: none;
  // The notification style has a bottom margin of its own
  margin: 0;
}

// Carbon gives a notification 18rem at least: too wide for a phone
.settings-form ::v-deep .bx--inline-notification {
  min-width: 0;
}

// Without it the browser sees a field under the bar as visible and does not scroll
.settings-form ::v-deep * {
  scroll-margin-bottom: 10rem;
}

// The bar is higher on a phone while the error shows
.settings-form.save-failed ::v-deep * {
  scroll-margin-bottom: 17rem;
}

.settings-form .save-bar ::v-deep * {
  scroll-margin-bottom: 0;
}

@media (max-width: 55.98rem) {
  .settings-section {
    gap: $spacing-06;
    padding: $spacing-06;
  }

  .section-intro {
    flex-basis: 10rem;
  }
}

@media (max-width: 37.48rem) {
  .settings-section {
    flex-direction: column;
    padding: $spacing-05;
  }

  .section-intro,
  .section-body {
    flex: none;
  }

  .save-bar {
    padding: $spacing-05;
  }
}
</style>
