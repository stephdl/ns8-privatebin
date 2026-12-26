<!--
  Copyright (C) 2026 Nethesis S.r.l.
  SPDX-License-Identifier: GPL-3.0-or-later
-->
<template>
  <cv-grid fullWidth>
    <cv-row>
      <cv-column class="page-title">
        <h2>{{ $t("documents.title") }}</h2>
      </cv-column>
    </cv-row>
    <cv-row>
      <cv-column>
        <p class="description">{{ $t("documents.description") }}</p>
      </cv-column>
    </cv-row>
    <cv-row v-if="running === false">
      <cv-column>
        <NsInlineNotification
          kind="warning"
          :title="$t('documents.stopped_title')"
          :description="$t('documents.stopped_description')"
          :actionLabel="$t('documents.go_to_status')"
          :showCloseButton="false"
          @action="goToAppPage(instanceName, 'status')"
        />
      </cv-column>
    </cv-row>
    <cv-row v-if="isCut">
      <cv-column>
        <NsInlineNotification
          kind="info"
          :title="$t('documents.cut_title')"
          :description="
            $t('documents.cut_description', {
              shown: documents.length,
              total,
            })
          "
          :showCloseButton="false"
        />
      </cv-column>
    </cv-row>
    <cv-row v-if="goneId">
      <cv-column>
        <NsInlineNotification
          kind="info"
          :title="$t('documents.gone_title')"
          :description="$t('documents.gone_description', { id: goneId })"
          :showCloseButton="true"
          :closeAriaLabel="core.$t('common.close')"
          @close="goneId = ''"
        />
      </cv-column>
    </cv-row>
    <cv-row>
      <cv-column>
        <cv-tile light>
          <NsEmptyState
            v-if="isNotConfigured"
            :title="$t('status.not_configured')"
          >
            <template #description>
              <p>{{ $t("documents.not_configured_description") }}</p>
              <NsButton
                kind="ghost"
                :icon="ArrowRight20"
                @click="goToAppPage(instanceName, 'settings')"
              >
                {{ $t("status.configure") }}
              </NsButton>
            </template>
          </NsEmptyState>
          <template v-else>
            <NsButton
              kind="secondary"
              :icon="Restart20"
              :loading="loading.list && isListLoaded"
              :disabled="
                loading.getConfiguration || loading.list || loading.search
              "
              @click="refresh"
            >
              {{ $t("documents.refresh") }}
            </NsButton>
            <div class="search">
              <!-- no spell checker: some send the text away -->
              <cv-search
                ref="search"
                :value="search"
                :label="$t('documents.search')"
                :placeholder="$t('documents.search')"
                :clear-aria-label="core.$t('common.clear_search')"
                :disabled="isSearchDisabled"
                :aria-invalid="isSearchInvalid ? 'true' : 'false'"
                aria-describedby="documents-search-text"
                autocomplete="off"
                spellcheck="false"
                @input="onSearchInput"
                @paste="onSearchPaste"
              />
              <div
                id="documents-search-text"
                :class="['search-text', { invalid: isSearchInvalid }]"
              >
                {{
                  isSearchInvalid
                    ? $t("documents.search_no_id")
                    : $t("documents.search_helper")
                }}
              </div>
            </div>
            <NsDataTable
              v-if="!isSearchInvalid || tableError"
              ref="table"
              :allRows="rows"
              :columns="columns"
              :rawColumns="rawColumns"
              :sortable="true"
              :pageSizes="[10, 25, 50, 100]"
              :overflow-menu="true"
              :isLoading="isTableLoading"
              :isErrorShown="Boolean(tableError)"
              :errorTitle="tableErrorTitle"
              :errorDescription="tableError"
              :itemsPerPageLabel="core.$t('pagination.items_per_page')"
              :rangeOfTotalItemsLabel="
                core.$t('pagination.range_of_total_items')
              "
              :ofTotalPagesLabel="core.$t('pagination.of_total_pages')"
              :backwardText="core.$t('pagination.previous_page')"
              :forwardText="core.$t('pagination.next_page')"
              :pageNumberLabel="core.$t('pagination.page_number')"
              @updatePage="tablePage = $event"
            >
              <template slot="empty-state">
                <NsEmptyState :title="emptyTitle">
                  <template #description>
                    {{ emptyDescription }}
                  </template>
                </NsEmptyState>
              </template>
              <template slot="data">
                <cv-data-table-row
                  v-for="row in tablePage"
                  :key="row.id"
                  :value="row.id"
                >
                  <cv-data-table-cell>
                    <span class="document-id">{{ row.id }}</span>
                  </cv-data-table-cell>
                  <cv-data-table-cell>
                    <span>{{ formatTime(row.created) }}</span>
                  </cv-data-table-cell>
                  <cv-data-table-cell>
                    <span>{{ expirationText(row) }}</span>
                    <NsTag
                      v-if="isExpired(row)"
                      kind="gray"
                      :label="$t('documents.expired')"
                      class="expired"
                    />
                  </cv-data-table-cell>
                  <cv-data-table-cell>
                    <span>{{ row.bytes | byteFormat }}</span>
                  </cv-data-table-cell>
                  <cv-data-table-cell class="table-overflow-menu-cell">
                    <cv-overflow-menu
                      flip-menu
                      class="table-overflow-menu"
                      :aria-label="$t('documents.remove')"
                    >
                      <cv-overflow-menu-item
                        danger
                        :disabled="running === false"
                        @click="showRemoveModal(row)"
                      >
                        {{ $t("documents.remove") }}
                      </cv-overflow-menu-item>
                    </cv-overflow-menu>
                  </cv-data-table-cell>
                </cv-data-table-row>
              </template>
            </NsDataTable>
          </template>
        </cv-tile>
      </cv-column>
    </cv-row>
    <!-- autoHideOff: the window must stay open during a removal -->
    <NsModal
      ref="removeModal"
      kind="danger"
      :visible="isRemoveModalShown"
      :autoHideOff="true"
      :isLoading="loading.remove"
      :primary-button-disabled="loading.remove"
      @modal-hide-request="hideRemoveModal"
      @secondary-click="hideRemoveModal"
      @primary-click="removeDocument"
    >
      <template slot="title">{{ $t("documents.remove_title") }}</template>
      <template slot="content">
        <template v-if="toRemove">
          <p>{{ $t("documents.remove_description") }}</p>
          <dl class="details">
            <dt>{{ $t("documents.col_id") }}</dt>
            <dd class="document-id">{{ toRemove.id }}</dd>
            <dt>{{ $t("documents.col_created") }}</dt>
            <dd>{{ formatTime(toRemove.created) }}</dd>
            <dt>{{ $t("documents.col_expires") }}</dt>
            <dd>{{ expirationText(toRemove) }}</dd>
            <dt>{{ $t("documents.col_size") }}</dt>
            <dd>{{ toRemove.bytes | byteFormat }}</dd>
          </dl>
          <NsInlineNotification
            v-if="error.remove"
            kind="error"
            :title="$t('action.remove-document')"
            :description="error.remove"
            :showCloseButton="false"
          />
        </template>
      </template>
      <template slot="secondary-button">{{
        core.$t("common.cancel")
      }}</template>
      <template slot="primary-button">{{
        $t("documents.remove_confirm")
      }}</template>
    </NsModal>
  </cv-grid>
</template>

<script>
import { mapState } from "vuex";
import {
  QueryParamService,
  TaskService,
  IconService,
  UtilService,
  PageTitleService,
} from "@nethserver/ns8-ui-lib";
import { readDocumentLink } from "@/documentLink";
import ModuleTask from "@/mixins/moduleTask";

export default {
  name: "Documents",
  mixins: [
    TaskService,
    QueryParamService,
    IconService,
    UtilService,
    PageTitleService,
    ModuleTask,
  ],
  pageTitle() {
    return this.$t("documents.title") + " - " + this.appName;
  },
  data() {
    return {
      // Never the search text: the library copies every key of q to the address
      q: {
        page: "documents",
      },
      urlCheckInterval: null,
      host: "",
      isConfigurationRead: false,
      documents: [],
      total: 0,
      isListLoaded: false,
      // Unknown until the first answer
      running: null,
      readAt: 0,
      // What may stay in the field, and its kind, from readDocumentLink
      search: "",
      kind: "empty",
      // Answer of the server for an ID that is not in the list
      found: null,
      // An answer with an old number is ignored
      listNumber: 0,
      searchNumber: 0,
      tablePage: [],
      isPageLeft: false,
      rawColumns: ["id", "created", "expiresOrder", "bytes"],
      isRemoveModalShown: false,
      toRemove: null,
      goneId: "",
      loading: {
        getConfiguration: false,
        list: false,
        search: false,
        remove: false,
      },
      error: {
        getConfiguration: "",
        list: "",
        search: "",
        remove: "",
      },
    };
  },
  computed: {
    ...mapState(["instanceName", "core", "appName"]),
    columns() {
      return ["col_id", "col_created", "col_expires", "col_size"].map((col) =>
        this.$t(`documents.${col}`)
      );
    },
    isNotConfigured() {
      return this.isConfigurationRead && !this.host;
    },
    isCut() {
      return this.isListLoaded && this.total > this.documents.length;
    },
    // Always a new array: the table sorts the one it receives
    rows() {
      let documents = [];

      if (this.kind === "empty") {
        documents = this.documents;
      } else if (this.kind === "part") {
        const part = this.search.toLowerCase();
        documents = this.documents.filter((d) => d.id.includes(part));
      } else if (this.kind === "id") {
        const loaded = this.documents.filter((d) => d.id === this.search);
        documents = loaded.length ? loaded : this.found || [];
      }
      return documents.map((d) => ({ ...d, expiresOrder: this.sortValue(d) }));
    },
    isSearchInvalid() {
      return this.kind === "none";
    },
    isSearchDisabled() {
      return (
        !this.isListLoaded ||
        this.loading.search ||
        Boolean(this.error.getConfiguration || this.error.list)
      );
    },
    isTableLoading() {
      return (
        this.loading.search ||
        (!this.isListLoaded &&
          (this.loading.getConfiguration || this.loading.list))
      );
    },
    tableError() {
      return (
        this.error.getConfiguration || this.error.list || this.error.search
      );
    },
    tableErrorTitle() {
      return this.error.getConfiguration
        ? this.$t("error.cannot_retrieve_configuration")
        : this.$t("action.search-documents");
    },
    emptyTitle() {
      return this.kind === "empty"
        ? this.$t("documents.no_documents")
        : this.$t("documents.no_match");
    },
    emptyDescription() {
      if (this.kind === "empty") {
        return this.$t("documents.no_documents_description");
      }
      return this.kind === "part" && this.isCut
        ? this.$t("documents.no_match_cut_description")
        : this.$t("documents.no_match_description");
    },
  },
  watch: {
    // The table loses the sort on new rows but keeps the arrow: sort again,
    // through its internal list of headings
    rows() {
      this.$nextTick(() => {
        const table = this.$refs.table;

        if (!table) {
          return;
        }
        const headings = table.registeredHeadings;
        const index = headings.findIndex((heading) =>
          ["ascending", "descending"].includes(heading.internalOrder)
        );

        if (index >= 0) {
          table.sortTable({ index, order: headings[index].internalOrder });
        }
      });
    },
    // NsModal has no property to disable Cancel
    "loading.remove": function (isRemoving) {
      this.$refs.removeModal.$refs.secondary.$el.disabled = isRemoving;
    },
  },
  beforeRouteEnter(to, from, next) {
    next((vm) => {
      vm.watchQueryData(vm);
      vm.urlCheckInterval = vm.initUrlBindingForApp(vm, vm.q.page);
    });
  },
  beforeRouteLeave(to, from, next) {
    clearInterval(this.urlCheckInterval);
    // A window left open would block the scrolling of the next page
    if (this.isRemoveModalShown) {
      this.$refs.removeModal.hide();
    }
    next();
  },
  created() {
    this.getConfiguration();
  },
  beforeDestroy() {
    this.listNumber += 1;
    this.searchNumber += 1;
    this.isPageLeft = true;
  },
  methods: {
    getConfiguration() {
      this.loading.getConfiguration = true;
      this.error.getConfiguration = "";
      const fail = (message) => {
        this.error.getConfiguration = message;
        this.loading.getConfiguration = false;
      };
      this.runModuleTask({
        action: "get-configuration",
        completed: (output) => {
          this.host = output.host;
          this.isConfigurationRead = true;
          this.loading.getConfiguration = false;

          if (this.host) {
            this.listDocuments();
          }
        },
        aborted: fail,
        failed: fail,
      });
    },
    refresh() {
      this.goneId = "";

      if (this.isConfigurationRead) {
        this.listDocuments();
      } else {
        this.getConfiguration();
      }
    },
    listDocuments() {
      // A task that ends late must not ask for the list from another page
      if (this.isPageLeft) {
        return;
      }
      this.listNumber += 1;
      const number = this.listNumber;
      this.loading.list = true;
      this.error.list = "";
      const fail = (message) => {
        if (number !== this.listNumber) {
          return;
        }
        this.dropSearch();
        this.documents = [];
        this.isListLoaded = false;
        this.error.list = message;
        this.loading.list = false;
      };
      this.runModuleTask({
        action: "search-documents",
        data: {},
        completed: (output) => {
          if (number !== this.listNumber) {
            return;
          }
          this.documents = output.documents;
          this.total = output.total;
          this.running = output.running;
          this.readAt = Date.now();
          this.isListLoaded = true;
          this.loading.list = false;
          this.searchId();
        },
        aborted: fail,
        failed: fail,
      });
    },
    dropSearch() {
      this.searchNumber += 1;
      this.found = null;
      this.loading.search = false;
      this.error.search = "";
    },
    // Asks the server for a full ID that is not in the list
    searchId() {
      this.dropSearch();

      if (
        this.kind !== "id" ||
        !this.isListLoaded ||
        this.documents.some((d) => d.id === this.search)
      ) {
        return;
      }
      const number = this.searchNumber;
      this.loading.search = true;
      const fail = (message) => {
        if (number !== this.searchNumber) {
          return;
        }
        this.error.search = message;
        this.loading.search = false;
      };
      this.runModuleTask({
        action: "search-documents",
        data: { id: this.search },
        completed: (output) => {
          if (number !== this.searchNumber) {
            return;
          }
          this.found = output.documents;
          this.running = output.running;
          this.readAt = Date.now();
          this.loading.search = false;
        },
        aborted: fail,
        failed: fail,
      });
    },
    onSearchInput(value) {
      // Text typed behind a full ID is dropped, or a key would come back letter by letter
      const isBehindId =
        this.kind === "id" &&
        value.length > this.search.length &&
        value.startsWith(this.search);
      this.applySearch(isBehindId ? this.search : value);
    },
    onSearchPaste(event) {
      if (!event.clipboardData) {
        return;
      }
      // The pasted key never enters the field
      event.preventDefault();
      const text = event.clipboardData.getData("text");

      if (text) {
        this.applySearch(text);
      }
    },
    applySearch(value) {
      const { kind, text } = readDocumentLink(value);
      const isSame = kind === this.kind && text === this.search;
      this.kind = kind;
      this.search = text;
      // cv-search does not follow a value that did not change.
      // There is no field anymore when a removal ends after the page was left.
      if (this.$refs.search) {
        this.$refs.search.internalValue = text;
      }

      if (!isSame || this.error.search) {
        this.searchId();
      }
    },
    sortValue(document) {
      // "readable" first: a damaged file has no expiration either
      if (!document.readable) {
        return -1;
      }
      return document.expires === null ? Infinity : document.expires;
    },
    formatTime(seconds) {
      return new Date(seconds * 1000).toLocaleString();
    },
    expirationText(document) {
      if (!document.readable) {
        return this.$t("documents.unknown");
      }
      return document.expires === null
        ? this.$t("documents.never")
        : this.formatTime(document.expires);
    },
    isExpired(document) {
      return (
        document.readable &&
        document.expires !== null &&
        document.expires * 1000 < this.readAt
      );
    },
    showRemoveModal(document) {
      this.goneId = "";
      this.error.remove = "";
      this.toRemove = document;
      this.isRemoveModalShown = true;
    },
    hideRemoveModal() {
      if (!this.loading.remove) {
        this.isRemoveModalShown = false;
      }
    },
    removeDocument() {
      const id = this.toRemove.id;
      this.error.remove = "";
      this.loading.remove = true;
      const fail = (message) => {
        this.error.remove = message;
        this.loading.remove = false;
      };
      this.runModuleTask({
        action: "remove-document",
        data: { id },
        isNotificationHidden: false,
        completed: () => {
          this.loading.remove = false;
          this.isRemoveModalShown = false;
          this.dropDocument(id);
        },
        validationFailed: (validationErrors, taskContext) => {
          this.removeRefused(id, validationErrors, taskContext);
        },
        aborted: fail,
        failed: fail,
      });
    },
    removeRefused(id, validationErrors, taskContext) {
      const reason = validationErrors[0] && validationErrors[0].error;
      this.loading.remove = false;

      if (reason === "document_not_found") {
        this.goneId = id;
        this.dropDocument(id);
      } else if (reason === "privatebin_not_running") {
        this.running = false;
      } else {
        this.error.remove = this.$t("error.validation_error");
        return;
      }
      this.isRemoveModalShown = false;
      // Neither is a failure: remove the red message of the core,
      // which it creates right after this handler
      setTimeout(() => this.deleteNotificationForApp(taskContext.id), 0);
    },
    dropDocument(id) {
      this.documents = this.documents.filter((d) => d.id !== id);

      if (this.found) {
        this.found = this.found.filter((d) => d.id !== id);
      }
      // "total" also counts the documents that are not listed
      this.total = Math.max(this.documents.length, this.total - 1);

      if (this.kind === "id" && this.search === id) {
        this.applySearch("");
      }
      // A list asked before the removal could bring the row back
      if (this.loading.list) {
        this.listDocuments();
      }
    },
  },
};
</script>

<style scoped lang="scss">
@import "../styles/carbon-utils";

.description {
  margin-bottom: $spacing-06;
}

.search {
  margin: $spacing-05 0;
}

.search-text {
  margin-top: $spacing-02;
  font-size: 0.75rem;
  color: $text-02;
}

.search-text.invalid {
  color: $danger-01;
}

.document-id {
  font-family: "IBM Plex Mono", Menlo, monospace;
}

.expired {
  margin-left: $spacing-03;
}

.details {
  display: grid;
  grid-template-columns: max-content 1fr;
  gap: $spacing-03 $spacing-05;
  margin: $spacing-05 0;
}

.details dt {
  font-weight: 600;
}
</style>
