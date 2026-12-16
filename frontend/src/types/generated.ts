// Generated from backend models. Do not edit.
export interface paths {
    "/api/v1/auth/change-password": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Change */
        post: operations["change_api_v1_auth_change_password_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/auth/csrf": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Get Csrf */
        get: operations["get_csrf_api_v1_auth_csrf_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/auth/forgot-password": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Forgot */
        post: operations["forgot_api_v1_auth_forgot_password_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/auth/github": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post?: never;
        /** Unlink Github */
        delete: operations["unlink_github_api_v1_auth_github_delete"];
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/auth/github/oauth/callback": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Finish Github Oauth */
        get: operations["finish_github_oauth_api_v1_auth_github_oauth_callback_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/auth/github/oauth/start": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Start Github Oauth */
        post: operations["start_github_oauth_api_v1_auth_github_oauth_start_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/auth/google/oauth/callback": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Finish Google Oauth */
        get: operations["finish_google_oauth_api_v1_auth_google_oauth_callback_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/auth/login": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Login */
        post: operations["login_api_v1_auth_login_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/auth/logout": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Logout */
        post: operations["logout_api_v1_auth_logout_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/auth/me": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Me */
        get: operations["me_api_v1_auth_me_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        /** Update Me */
        patch: operations["update_me_api_v1_auth_me_patch"];
        trace?: never;
    };
    "/api/v1/auth/oauth/github/login": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Start Github Login */
        post: operations["start_github_login_api_v1_auth_oauth_github_login_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/auth/oauth/google/login": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Start Google Login */
        post: operations["start_google_login_api_v1_auth_oauth_google_login_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/auth/register": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Register */
        post: operations["register_api_v1_auth_register_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/auth/resend-verification": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Resend */
        post: operations["resend_api_v1_auth_resend_verification_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/auth/reset-password": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Reset */
        post: operations["reset_api_v1_auth_reset_password_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/auth/verify-email": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Verify */
        post: operations["verify_api_v1_auth_verify_email_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/capabilities": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Capabilities */
        get: operations["capabilities_api_v1_capabilities_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/chatbot/guide": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Guide */
        get: operations["guide_api_v1_chatbot_guide_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/github/webhook": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Webhook */
        post: operations["webhook_api_v1_github_webhook_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/invites/accept": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Accept Invite */
        post: operations["accept_invite_api_v1_invites_accept_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/invites/pending": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Pending Invites */
        get: operations["pending_invites_api_v1_invites_pending_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/notifications": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** List Notifications */
        get: operations["list_notifications_api_v1_notifications_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/notifications/read-all": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Mark All Read */
        post: operations["mark_all_read_api_v1_notifications_read_all_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/notifications/unread-count": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Unread Count */
        get: operations["unread_count_api_v1_notifications_unread_count_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/notifications/{notification_id}/read": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Mark Read */
        post: operations["mark_read_api_v1_notifications__notification_id__read_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Listing */
        get: operations["listing_api_v1_projects_get"];
        put?: never;
        /** Create */
        post: operations["create_api_v1_projects_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Detail */
        get: operations["detail_api_v1_projects__project_id__get"];
        put?: never;
        post?: never;
        /** Delete */
        delete: operations["delete_api_v1_projects__project_id__delete"];
        options?: never;
        head?: never;
        /** Update */
        patch: operations["update_api_v1_projects__project_id__patch"];
        trace?: never;
    };
    "/api/v1/projects/{project_id}/activity": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Activity */
        get: operations["activity_api_v1_projects__project_id__activity_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/analysis-jobs": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Listing */
        get: operations["listing_api_v1_projects__project_id__analysis_jobs_get"];
        put?: never;
        /** Create */
        post: operations["create_api_v1_projects__project_id__analysis_jobs_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/analysis-jobs/{identity}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Get */
        get: operations["get_api_v1_projects__project_id__analysis_jobs__identity__get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/analysis-jobs/{identity}/impact": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Impact Result */
        get: operations["impact_result_api_v1_projects__project_id__analysis_jobs__identity__impact_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/analysis-jobs/{identity}/resume": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Resume */
        post: operations["resume_api_v1_projects__project_id__analysis_jobs__identity__resume_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/architecture": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Architecture */
        get: operations["architecture_api_v1_projects__project_id__architecture_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/architecture/context-preview": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Preview */
        post: operations["preview_api_v1_projects__project_id__architecture_context_preview_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/architecture/generations": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Generate */
        post: operations["generate_api_v1_projects__project_id__architecture_generations_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/architecture/generations/{identity}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Generation */
        get: operations["generation_api_v1_projects__project_id__architecture_generations__identity__get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/architecture/source": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Source */
        get: operations["source_api_v1_projects__project_id__architecture_source_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/architecture/system": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Get */
        get: operations["get_api_v1_projects__project_id__architecture_system_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/architecture/system/context-preview": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Context */
        post: operations["context_api_v1_projects__project_id__architecture_system_context_preview_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/architecture/system/generations": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Generate */
        post: operations["generate_api_v1_projects__project_id__architecture_system_generations_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/architecture/system/inventory": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Inventory */
        get: operations["inventory_api_v1_projects__project_id__architecture_system_inventory_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/architecture/system/jobs": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Prepare */
        post: operations["prepare_api_v1_projects__project_id__architecture_system_jobs_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/architecture/system/jobs/{identity}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Job */
        get: operations["job_api_v1_projects__project_id__architecture_system_jobs__identity__get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/architecture/system/jobs/{identity}/resume": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Resume */
        post: operations["resume_api_v1_projects__project_id__architecture_system_jobs__identity__resume_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/architecture/system/render": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Render */
        get: operations["render_api_v1_projects__project_id__architecture_system_render_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/architecture/system/source": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Source */
        get: operations["source_api_v1_projects__project_id__architecture_system_source_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/archive": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Archive */
        post: operations["archive_api_v1_projects__project_id__archive_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/assistance/ai": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Assistance List */
        get: operations["assistance_list_api_v1_projects__project_id__assistance_ai_get"];
        put?: never;
        /** Assistance */
        post: operations["assistance_api_v1_projects__project_id__assistance_ai_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/assistance/ai/{request_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Assistance Get */
        get: operations["assistance_get_api_v1_projects__project_id__assistance_ai__request_id__get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/assistant/check": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Check */
        post: operations["check_api_v1_projects__project_id__assistant_check_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/assistant/notifications": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Notifications */
        get: operations["notifications_api_v1_projects__project_id__assistant_notifications_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/assistant/notifications/{notification_id}/read": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Mark Read */
        post: operations["mark_read_api_v1_projects__project_id__assistant_notifications__notification_id__read_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/assistant/overview": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Overview */
        post: operations["overview_api_v1_projects__project_id__assistant_overview_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/assistant/threads": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Threads */
        get: operations["threads_api_v1_projects__project_id__assistant_threads_get"];
        put?: never;
        /** Create Thread */
        post: operations["create_thread_api_v1_projects__project_id__assistant_threads_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/assistant/threads/{thread_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post?: never;
        /** Delete Thread */
        delete: operations["delete_thread_api_v1_projects__project_id__assistant_threads__thread_id__delete"];
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/assistant/threads/{thread_id}/messages": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Messages */
        get: operations["messages_api_v1_projects__project_id__assistant_threads__thread_id__messages_get"];
        put?: never;
        /** Send */
        post: operations["send_api_v1_projects__project_id__assistant_threads__thread_id__messages_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/assistant/threads/{thread_id}/preview": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Preview */
        post: operations["preview_api_v1_projects__project_id__assistant_threads__thread_id__preview_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/assistant/v2/consent-preview": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Preview */
        post: operations["preview_api_v1_projects__project_id__assistant_v2_consent_preview_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/assistant/v2/consents": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Grant */
        post: operations["grant_api_v1_projects__project_id__assistant_v2_consents_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/assistant/v2/consents/{consent_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post?: never;
        /** Revoke */
        delete: operations["revoke_api_v1_projects__project_id__assistant_v2_consents__consent_id__delete"];
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/assistant/v2/context": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Context */
        get: operations["context_api_v1_projects__project_id__assistant_v2_context_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/assistant/v2/prepare": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Prepare */
        post: operations["prepare_api_v1_projects__project_id__assistant_v2_prepare_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/assistant/v2/threads": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Threads */
        get: operations["threads_api_v1_projects__project_id__assistant_v2_threads_get"];
        put?: never;
        /** Thread */
        post: operations["thread_api_v1_projects__project_id__assistant_v2_threads_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/assistant/v2/threads/{thread_id}/messages": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Messages */
        get: operations["messages_api_v1_projects__project_id__assistant_v2_threads__thread_id__messages_get"];
        put?: never;
        /** Send */
        post: operations["send_api_v1_projects__project_id__assistant_v2_threads__thread_id__messages_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/assistant/watch": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Watch */
        get: operations["watch_api_v1_projects__project_id__assistant_watch_get"];
        /** Save Watch */
        put: operations["save_watch_api_v1_projects__project_id__assistant_watch_put"];
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/changes/cached": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Cached Changes */
        get: operations["cached_changes_api_v1_projects__project_id__changes_cached_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/changes/service-overview": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Service Impact Overview */
        get: operations["service_impact_overview_api_v1_projects__project_id__changes_service_overview_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/changes/service-overview/ai-summary": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Generate Service Overview Ai */
        post: operations["generate_service_overview_ai_api_v1_projects__project_id__changes_service_overview_ai_summary_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/changes/service-overview/service-ai": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Generate Service Deep Ai */
        post: operations["generate_service_deep_ai_api_v1_projects__project_id__changes_service_overview_service_ai_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/commits/{commit}/impact-ack": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        /** Set Commit Impact Ack */
        put: operations["set_commit_impact_ack_api_v1_projects__project_id__commits__commit__impact_ack_put"];
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/commits/{commit}/impact-status": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Commit Impact Team Status */
        get: operations["commit_impact_team_status_api_v1_projects__project_id__commits__commit__impact_status_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/diagrams/{commit}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Build */
        post: operations["build_api_v1_projects__project_id__diagrams__commit__post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/diagrams/{commit}/directory": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Directory */
        get: operations["directory_api_v1_projects__project_id__diagrams__commit__directory_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/diagrams/{commit}/state/{mode}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** State */
        get: operations["state_api_v1_projects__project_id__diagrams__commit__state__mode__get"];
        /** Save State */
        put: operations["save_state_api_v1_projects__project_id__diagrams__commit__state__mode__put"];
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/graph-comparisons": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Versions */
        post: operations["versions_api_v1_projects__project_id__graph_comparisons_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/impact-explanations": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** List Impact Explanations */
        get: operations["list_impact_explanations_api_v1_projects__project_id__impact_explanations_get"];
        put?: never;
        /** Generate Impact Explanation */
        post: operations["generate_impact_explanation_api_v1_projects__project_id__impact_explanations_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/impact-explanations/preview": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Preview Impact Explanation */
        post: operations["preview_impact_explanation_api_v1_projects__project_id__impact_explanations_preview_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/invites": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** List Invites */
        get: operations["list_invites_api_v1_projects__project_id__invites_get"];
        put?: never;
        /** Create Invite */
        post: operations["create_invite_api_v1_projects__project_id__invites_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/invites/{invite_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post?: never;
        /** Revoke Invite */
        delete: operations["revoke_invite_api_v1_projects__project_id__invites__invite_id__delete"];
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/members": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** List Members */
        get: operations["list_members_api_v1_projects__project_id__members_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/members/me/watch-paths": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        /** Update Watch Paths */
        put: operations["update_watch_paths_api_v1_projects__project_id__members_me_watch_paths_put"];
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/members/watch-options": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Watch Scope Options */
        get: operations["watch_scope_options_api_v1_projects__project_id__members_watch_options_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/members/{member_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post?: never;
        /** Remove Member */
        delete: operations["remove_member_api_v1_projects__project_id__members__member_id__delete"];
        options?: never;
        head?: never;
        /** Update Member Github */
        patch: operations["update_member_github_api_v1_projects__project_id__members__member_id__patch"];
        trace?: never;
    };
    "/api/v1/projects/{project_id}/members/{member_id}/watch-paths": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        /** Update Member Watch Paths */
        put: operations["update_member_watch_paths_api_v1_projects__project_id__members__member_id__watch_paths_put"];
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/notes": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Listing */
        get: operations["listing_api_v1_projects__project_id__notes_get"];
        put?: never;
        /** Create */
        post: operations["create_api_v1_projects__project_id__notes_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/notes/{note_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        /** Update */
        patch: operations["update_api_v1_projects__project_id__notes__note_id__patch"];
        trace?: never;
    };
    "/api/v1/projects/{project_id}/notifications/sync-latest": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Sync Latest */
        post: operations["sync_latest_api_v1_projects__project_id__notifications_sync_latest_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/notifications/{notification_id}/ai-preview": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Ai Preview */
        post: operations["ai_preview_api_v1_projects__project_id__notifications__notification_id__ai_preview_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/notifications/{notification_id}/ai-summary": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Ai Summary */
        post: operations["ai_summary_api_v1_projects__project_id__notifications__notification_id__ai_summary_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/recover": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Recover */
        post: operations["recover_api_v1_projects__project_id__recover_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/repository": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Repository */
        get: operations["repository_api_v1_projects__project_id__repository_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/repository-sync": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Status */
        get: operations["status_api_v1_projects__project_id__repository_sync_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/repository-sync/check": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Check */
        post: operations["check_api_v1_projects__project_id__repository_sync_check_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/repository/commits/{commit}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Commit */
        get: operations["commit_api_v1_projects__project_id__repository_commits__commit__get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/restore": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Restore */
        post: operations["restore_api_v1_projects__project_id__restore_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/runs": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Listing */
        get: operations["listing_api_v1_projects__project_id__runs_get"];
        put?: never;
        /** Create */
        post: operations["create_api_v1_projects__project_id__runs_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/runs/{run_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Detail */
        get: operations["detail_api_v1_projects__project_id__runs__run_id__get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/runs/{run_id}/ai": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Request Ai */
        post: operations["request_ai_api_v1_projects__project_id__runs__run_id__ai_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/runs/{run_id}/ai/{request_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Detail */
        get: operations["detail_api_v1_projects__project_id__runs__run_id__ai__request_id__get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/runs/{run_id}/export": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Run */
        post: operations["run_api_v1_projects__project_id__runs__run_id__export_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/runs/{run_id}/report": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Report */
        get: operations["report_api_v1_projects__project_id__runs__run_id__report_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/scenario-comparisons": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Compare */
        post: operations["compare_api_v1_projects__project_id__scenario_comparisons_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/scenarios": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Listing */
        get: operations["listing_api_v1_projects__project_id__scenarios_get"];
        put?: never;
        /** Create */
        post: operations["create_api_v1_projects__project_id__scenarios_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/scenarios/{scenario_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Detail */
        get: operations["detail_api_v1_projects__project_id__scenarios__scenario_id__get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/scenarios/{scenario_id}/export": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Scenario */
        post: operations["scenario_api_v1_projects__project_id__scenarios__scenario_id__export_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/scenarios/{scenario_id}/graph": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Graph */
        get: operations["graph_api_v1_projects__project_id__scenarios__scenario_id__graph_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/scenarios/{scenario_id}/source": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Source */
        get: operations["source_api_v1_projects__project_id__scenarios__scenario_id__source_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/snapshots": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Materialize */
        post: operations["materialize_api_v1_projects__project_id__snapshots_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/snapshots/{commit}/calls": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Calls */
        get: operations["calls_api_v1_projects__project_id__snapshots__commit__calls_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/snapshots/{commit}/graph": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Graph */
        get: operations["graph_api_v1_projects__project_id__snapshots__commit__graph_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/snapshots/{commit}/hotspots": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Hotspots */
        get: operations["hotspots_api_v1_projects__project_id__snapshots__commit__hotspots_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/snapshots/{commit}/impact": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Impact */
        get: operations["impact_api_v1_projects__project_id__snapshots__commit__impact_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/snapshots/{commit}/nodes": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Nodes */
        get: operations["nodes_api_v1_projects__project_id__snapshots__commit__nodes_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/snapshots/{commit}/reading-guide": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Guide */
        get: operations["guide_api_v1_projects__project_id__snapshots__commit__reading_guide_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/snapshots/{commit}/search": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Search */
        post: operations["search_api_v1_projects__project_id__snapshots__commit__search_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/snapshots/{commit}/source": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Source */
        get: operations["source_api_v1_projects__project_id__snapshots__commit__source_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/snapshots/{commit}/tree": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Tree */
        get: operations["tree_api_v1_projects__project_id__snapshots__commit__tree_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/tree": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Tree */
        get: operations["tree_api_v1_projects__project_id__tree_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/view-state": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** View */
        get: operations["view_api_v1_projects__project_id__view_state_get"];
        /** Save */
        put: operations["save_api_v1_projects__project_id__view_state_put"];
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/reporting/views": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Create */
        post: operations["create_api_v1_reporting_views_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/reporting/views/{view_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Read */
        get: operations["read_api_v1_reporting_views__view_id__get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/reporting/views/{view_id}/csv": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Download */
        post: operations["download_api_v1_reporting_views__view_id__csv_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/reporting/views/{view_id}/runs": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Listing */
        get: operations["listing_api_v1_reporting_views__view_id__runs_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/reporting/views/{view_id}/usage": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Usage */
        get: operations["usage_api_v1_reporting_views__view_id__usage_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/usage": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Usage */
        get: operations["usage_api_v1_usage_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/health": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Health */
        get: operations["health_health_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/repositories/inspect": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Inspect Repository */
        post: operations["inspect_repository_repositories_inspect_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/repositories/tree": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Repository Tree */
        post: operations["repository_tree_repositories_tree_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/repository-analyses": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Analyze Repository */
        post: operations["analyze_repository_repository_analyses_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
}
export type webhooks = Record<string, never>;
export interface components {
    schemas: {
        /** Activity */
        Activity: {
            /** Action */
            action: string;
            /**
             * Created At
             * Format: date-time
             */
            created_at: string;
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /** Object Id */
            object_id: string;
            /**
             * Project Id
             * Format: uuid
             */
            project_id: string;
        };
        /** ActivityPage */
        ActivityPage: {
            /** Items */
            items: components["schemas"]["Activity"][];
            /** Next Cursor */
            next_cursor?: string | null;
        };
        /** AffectedMemberView */
        AffectedMemberView: {
            /**
             * Ack Note
             * @default
             */
            ack_note?: string;
            /** Ack Status */
            ack_status?: ("verified_safe" | "needs_discussion") | null;
            /** Ack Updated At */
            ack_updated_at?: string | null;
            /** Avatar Url */
            avatar_url?: string | null;
            /**
             * Cross Service Count
             * @default 0
             */
            cross_service_count?: number;
            /** Cross Service Reasons */
            cross_service_reasons?: string[];
            /** Display Name */
            display_name: string;
            /** Github Login */
            github_login?: string | null;
            /**
             * High Count
             * @default 0
             */
            high_count?: number;
            /** Impacted Files */
            impacted_files?: string[];
            /**
             * Is Author
             * @default false
             */
            is_author?: boolean;
            /** Matched Watch Paths */
            matched_watch_paths?: string[];
            /**
             * Medium Count
             * @default 0
             */
            medium_count?: number;
            /** Reason */
            reason?: ("direct_change" | "impact_propagation") | null;
            /**
             * Role
             * @enum {string}
             */
            role: "owner" | "member";
            /**
             * Test Count
             * @default 0
             */
            test_count?: number;
            /**
             * User Id
             * Format: uuid
             */
            user_id: string;
        };
        /** AiJob */
        AiJob: {
            /**
             * Action
             * @enum {string}
             */
            action: "commit" | "hypothesis" | "reading_guide" | "search" | "file" | "folder" | "overview" | "chat" | "changes" | "architecture";
            /** Context Hash */
            context_hash?: string | null;
            /**
             * Created At
             * Format: date-time
             */
            created_at: string;
            /** Finished At */
            finished_at: string | null;
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /** Provenance */
            provenance?: {
                [key: string]: unknown;
            };
            result: components["schemas"]["NarrativeResult"] | null;
            /** Run Id */
            run_id: string | null;
            /**
             * Schema Version
             * @default 1.0.0
             * @constant
             */
            schema_version?: "1.0.0";
            /**
             * Scope Key
             * @default
             */
            scope_key?: string;
            /**
             * Status
             * @enum {string}
             */
            status: "queued" | "running" | "completed" | "failed";
        };
        /** AiQuota */
        AiQuota: {
            /**
             * Available Calls
             * @default 0
             */
            available_calls?: number;
            /** Blocked Reason */
            blocked_reason?: "ai_quota_exhausted" | null;
            /**
             * Can Request
             * @default false
             */
            can_request?: boolean;
            /** Cap Micro Usd */
            cap_micro_usd: number;
            /** Granted Calls */
            granted_calls: number;
            /** Known Actual Micro Usd */
            known_actual_micro_usd: number;
            /** Reserved Micro Usd */
            reserved_micro_usd: number;
            /** Unknown Actual Count */
            unknown_actual_count: number;
            /** Used Calls */
            used_calls: number;
        };
        /** AiRequest */
        AiRequest: {
            /**
             * Allow Metadata Egress
             * @default false
             */
            allow_metadata_egress?: boolean;
            /** Idempotency Key */
            idempotency_key: string;
            /**
             * Question
             * @default Giải thích ảnh hưởng từ bằng chứng phân tích.
             */
            question?: string;
        };
        /** AnalysisReport */
        AnalysisReport: {
            /**
             * Analysis Duration Seconds
             * @default null
             */
            analysis_duration_seconds?: number | null;
            /**
             * Analysis Status
             * @enum {string}
             */
            analysis_status: "completed" | "partial" | "failed" | "not_implemented";
            commits: components["schemas"]["CommitPair"];
            /**
             * Data Kind
             * @enum {string}
             */
            data_kind: "demo" | "real";
            /** Evidence */
            evidence: components["schemas"]["EvidenceReference"][];
            /** Execution Results */
            execution_results: components["schemas"]["ExecutionResult"][];
            /**
             * Execution Status
             * @enum {string}
             */
            execution_status: "not_run" | "completed" | "partial" | "error";
            /** Findings */
            findings: components["schemas"]["ImpactFinding"][];
            /**
             * Llm Cost Usd
             * @default null
             */
            llm_cost_usd?: number | null;
            /** Notes */
            notes?: string[];
            /** Report Id */
            report_id: string;
            /** Repository */
            repository: string;
            /**
             * Schema Version
             * @default 1.0.0
             * @constant
             */
            schema_version?: "1.0.0";
            selection: components["schemas"]["TestSelection"];
        };
        /** AnalysisRequest */
        AnalysisRequest: {
            commits: components["schemas"]["CommitPair"];
            /** Repository */
            repository: string;
            /**
             * Schema Version
             * @default 1.0.0
             * @constant
             */
            schema_version?: "1.0.0";
        };
        /** AnalysisStages */
        AnalysisStages: {
            changes: components["schemas"]["StageResult_ChangePayload_"];
            evidence: components["schemas"]["StageResult_EvidencePayload_"];
            graph: components["schemas"]["StageResult_GraphPayload_"];
            impact: components["schemas"]["StageResult_ImpactPayload_"];
            inventory: components["schemas"]["StageResult_InventoryPayload_"];
            retrieval: components["schemas"]["StageResult_RetrievalPayload_"];
            review_ordering: components["schemas"]["StageResult_ReviewPayload_"];
            snapshots: components["schemas"]["StageResult_SnapshotPayload_"];
        };
        /** ArchitectureArtifact */
        ArchitectureArtifact: {
            /**
             * Artifact Kind
             * @default semantic_architecture
             * @constant
             */
            artifact_kind?: "semantic_architecture";
            /** Commit */
            commit: string;
            /** Context Hash */
            context_hash: string;
            /** Created At */
            created_at: string;
            diagram: components["schemas"]["DiagramDocument"];
            /** Evidence */
            evidence: components["schemas"]["GraphEvidence"][];
            meaning: components["schemas"]["ArchitectureMeaning"];
            /** Model */
            model?: string | null;
            /**
             * Origin
             * @default static
             * @enum {string}
             */
            origin?: "static" | "gemini" | "nvidia";
            /** Repository Url */
            repository_url: string;
            /**
             * Schema Version
             * @default 2.0.0
             * @constant
             */
            schema_version?: "2.0.0";
            /** Usage */
            usage?: {
                [key: string]: unknown;
            } | null;
        };
        /** ArchitectureComponent */
        ArchitectureComponent: {
            /**
             * Basis
             * @default documented
             * @enum {string}
             */
            basis?: "source" | "documented";
            /** Evidence Ids */
            evidence_ids: string[];
            /** Id */
            id: string;
            /**
             * Kind
             * @enum {string}
             */
            kind: "user" | "frontend" | "backend" | "library" | "tool" | "catalog" | "data" | "external" | "workflow" | "documentation";
            /** Label */
            label: string;
            /** Role */
            role: string;
        };
        /** ArchitectureConnection */
        ArchitectureConnection: {
            /**
             * Basis
             * @default documented
             * @enum {string}
             */
            basis?: "source" | "documented";
            /** Evidence Ids */
            evidence_ids: string[];
            /** Id */
            id: string;
            /** Label */
            label: string;
            /** Source */
            source: string;
            /** Target */
            target: string;
        };
        /** ArchitectureExcerpt */
        ArchitectureExcerpt: {
            /** Content */
            content: string;
            evidence: components["schemas"]["GraphEvidence"];
        };
        /** ArchitectureGenerate */
        ArchitectureGenerate: {
            /**
             * Allow Excerpt Egress
             * @default false
             */
            allow_excerpt_egress?: boolean;
            /**
             * Allow Metadata Egress
             * @default false
             */
            allow_metadata_egress?: boolean;
            /** Commit */
            commit: string;
            /** Context Hash */
            context_hash: string;
            /** Idempotency Key */
            idempotency_key: string;
        };
        /** ArchitectureMeaning */
        ArchitectureMeaning: {
            /** Components */
            components: components["schemas"]["ArchitectureComponent"][];
            /** Connections */
            connections: components["schemas"]["ArchitectureConnection"][];
            /** Introduction */
            introduction: string;
            /** Limitations */
            limitations?: string[];
            /**
             * Project Type
             * @enum {string}
             */
            project_type: "web" | "library" | "cli" | "toolkit" | "documentation" | "mixed" | "unknown";
            /** Walkthrough */
            walkthrough?: string[];
        };
        /** ArchitecturePreview */
        ArchitecturePreview: {
            /** Bytes */
            bytes: number;
            /** Commit */
            commit: string;
            /** Context Hash */
            context_hash: string;
            /** Excerpts */
            excerpts: components["schemas"]["ArchitectureExcerpt"][];
            /** Limitations */
            limitations: string[];
            /**
             * Provider
             * @default AI
             */
            provider?: string;
        };
        /** ArchitectureView */
        ArchitectureView: {
            active_job?: components["schemas"]["RepositoryJob"] | null;
            artifact?: components["schemas"]["ArchitectureArtifact"] | null;
            /** Current Commit */
            current_commit?: string | null;
            /**
             * Default Branch
             * @default
             */
            default_branch?: string;
            /** Notice */
            notice?: string | null;
            /**
             * Update Available
             * @default false
             */
            update_available?: boolean;
        };
        /** AssistanceAiRequest */
        AssistanceAiRequest: {
            /**
             * Action
             * @enum {string}
             */
            action: "hypothesis" | "reading_guide" | "search" | "file" | "folder";
            /**
             * Allow Excerpt Egress
             * @default false
             */
            allow_excerpt_egress?: boolean;
            /**
             * Allow Metadata Egress
             * @default false
             */
            allow_metadata_egress?: boolean;
            /** Commit */
            commit: string;
            /** Excerpts */
            excerpts?: components["schemas"]["ExcerptRange"][];
            /** Idempotency Key */
            idempotency_key: string;
            /** Path */
            path?: string | null;
            /**
             * Question
             * @default
             */
            question?: string;
            /** Scenario Id */
            scenario_id?: string | null;
        };
        /** AssistantFact */
        AssistantFact: {
            /** Evidence */
            evidence?: components["schemas"]["GraphEvidence"][];
            /** Text */
            text: string;
        };
        /** AssistantMessage */
        AssistantMessage: {
            ai?: components["schemas"]["AiJob"] | null;
            /**
             * Created At
             * Format: date-time
             */
            created_at: string;
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /** Question */
            question: string;
            reply: components["schemas"]["AssistantReply"];
            /**
             * Schema Version
             * @default 1.0.0
             * @constant
             */
            schema_version?: "1.0.0";
            /**
             * Thread Id
             * Format: uuid
             */
            thread_id: string;
        };
        /** AssistantReply */
        AssistantReply: {
            /** Commit */
            commit: string;
            coverage: components["schemas"]["GraphCoverage"];
            /** Excerpts */
            excerpts?: components["schemas"]["SourceRange"][];
            /** Facts */
            facts?: components["schemas"]["AssistantFact"][];
            /**
             * Kind
             * @enum {string}
             */
            kind: "overview" | "search" | "changes" | "no_evidence";
            /** Limitations */
            limitations: string[];
            /**
             * Schema Version
             * @default 1.0.0
             * @constant
             */
            schema_version?: "1.0.0";
            /** Summary */
            summary: string;
        };
        /** AssistantThread */
        AssistantThread: {
            /** Commit */
            commit: string;
            /** Config Digest */
            config_digest: string;
            /**
             * Created At
             * Format: date-time
             */
            created_at: string;
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /**
             * Project Id
             * Format: uuid
             */
            project_id: string;
            /**
             * Schema Version
             * @default 1.0.0
             * @constant
             */
            schema_version?: "1.0.0";
            /** Title */
            title: string;
        };
        /** AuthErrorResponse */
        AuthErrorResponse: {
            /** Code */
            code: string;
            /** Message */
            message: string;
            /**
             * Schema Version
             * @default 1.0.0
             * @constant
             */
            schema_version?: "1.0.0";
        };
        /** AuthMessage */
        AuthMessage: {
            /** Message */
            message: string;
            /**
             * Schema Version
             * @default 1.0.0
             * @constant
             */
            schema_version?: "1.0.0";
        };
        /** CachedCommitImpactView */
        CachedCommitImpactView: {
            /**
             * Available
             * @default false
             */
            available?: boolean;
            impact?: components["schemas"]["CommitImpact"] | null;
            job?: components["schemas"]["RepositoryJob"] | null;
            /**
             * Schema Version
             * @default 1.0.0
             * @constant
             */
            schema_version?: "1.0.0";
        };
        /** CallPaths */
        CallPaths: {
            /**
             * Interpretation
             * @default static_paths_not_runtime
             * @constant
             */
            interpretation?: "static_paths_not_runtime";
            /** Nodes */
            nodes?: components["schemas"]["ExplorerNode"][];
            /** Paths */
            paths: string[][];
            /** Truncated */
            truncated: boolean;
            /** Unresolved */
            unresolved: components["schemas"]["UnresolvedRelation"][];
        };
        /** ChangeNotification */
        ChangeNotification: {
            /**
             * Created At
             * Format: date-time
             */
            created_at: string;
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /** Read At */
            read_at: string | null;
            report: components["schemas"]["ChangeReport"];
            /**
             * Schema Version
             * @default 1.0.0
             * @constant
             */
            schema_version?: "1.0.0";
        };
        /** ChangePayload */
        ChangePayload: {
            /** Components */
            components: components["schemas"]["StageComponent"][];
            /** Files */
            files: components["schemas"]["FileCoverage"][];
        };
        /** ChangeReport */
        ChangeReport: {
            /** Base */
            base: string;
            base_coverage: components["schemas"]["GraphCoverage"];
            /** Branch */
            branch: string;
            /** Changes */
            changes: components["schemas"]["ChangedComponent"][];
            /** Config Digest */
            config_digest: string;
            /** Impacts Truncated */
            impacts_truncated: boolean;
            /** Limitations */
            limitations: string[];
            /**
             * Schema Version
             * @default 1.0.0
             * @constant
             */
            schema_version?: "1.0.0";
            /** Scope */
            scope: string[];
            /** Scope Impacts */
            scope_impacts: components["schemas"]["ScopeImpact"][];
            /** Target */
            target: string;
            target_coverage: components["schemas"]["GraphCoverage"];
        };
        /** ChangedComponent */
        ChangedComponent: {
            /**
             * Change
             * @enum {string}
             */
            change: "added" | "modified" | "deleted" | "renamed";
            /** Path */
            path: string;
            /**
             * Previous Path
             * @default null
             */
            previous_path?: string | null;
            /**
             * Schema Version
             * @default 1.0.0
             * @constant
             */
            schema_version?: "1.0.0";
            /**
             * Symbol
             * @default null
             */
            symbol?: string | null;
        };
        /** ChangedServiceSummary */
        ChangedServiceSummary: {
            /**
             * Added Files
             * @default 0
             */
            added_files?: number;
            /**
             * Added Lines
             * @default 0
             */
            added_lines?: number;
            /**
             * Boundary Scope
             * @default boundary
             * @enum {string}
             */
            boundary_scope?: "boundary" | "internal_logic" | "contained";
            /** Category */
            category: string;
            /** Changed File Count */
            changed_file_count: number;
            /** Changed Files */
            changed_files?: string[];
            /** Changed Symbols */
            changed_symbols?: string[];
            /**
             * Cosmetic Only
             * @default false
             */
            cosmetic_only?: boolean;
            /**
             * Deleted Files
             * @default 0
             */
            deleted_files?: number;
            /** Downstream Dependencies */
            downstream_dependencies?: string[];
            /**
             * Filter Prefix
             * @default
             */
            filter_prefix?: string;
            /** Id */
            id: string;
            /** Impacted Endpoints */
            impacted_endpoints?: string[];
            /**
             * Internal Direct Count
             * @default 0
             */
            internal_direct_count?: number;
            /**
             * Internal Indirect Count
             * @default 0
             */
            internal_indirect_count?: number;
            /** Label */
            label: string;
            /**
             * Modified Files
             * @default 0
             */
            modified_files?: number;
            /**
             * Observational Only
             * @default false
             */
            observational_only?: boolean;
            /** Owner Names */
            owner_names?: string[];
            /**
             * Removed Lines
             * @default 0
             */
            removed_lines?: number;
            /**
             * Technology
             * @default
             */
            technology?: string;
            /** Touched Layers */
            touched_layers?: string[];
            /** Upstream Callers */
            upstream_callers?: string[];
            /** Watch Path */
            watch_path?: string | null;
            /**
             * What Changed Summary
             * @default
             */
            what_changed_summary?: string;
        };
        /** ChangedSymbol */
        ChangedSymbol: {
            /**
             * Change
             * @enum {string}
             */
            change: "added" | "modified" | "deleted";
            /**
             * Kind
             * @enum {string}
             */
            kind: "function" | "class" | "method";
            /** Line End */
            line_end?: number | null;
            /** Line Start */
            line_start?: number | null;
            /** Name */
            name: string;
        };
        /** ChatAnswer */
        ChatAnswer: {
            /** Changes */
            changes?: components["schemas"]["ChatChange"][];
            /** Flow */
            flow?: string[];
            /** Limitations */
            limitations?: string[];
            /** Next Steps */
            next_steps?: string[];
            /**
             * Schema Version
             * @default 2.0.0
             * @constant
             */
            schema_version?: "2.0.0";
            /** Summary */
            summary: string;
        };
        /** ChatChange */
        ChatChange: {
            /** Evidence Ids */
            evidence_ids?: string[];
            /** Explanation */
            explanation: string;
            /**
             * Kind
             * @enum {string}
             */
            kind: "existing" | "modify" | "add" | "uncertain";
            /** Paths */
            paths?: string[];
            /** Title */
            title: string;
        };
        /** ChatConsentInput */
        ChatConsentInput: {
            /** Allow Metadata */
            allow_metadata: boolean;
            /**
             * Allow Source
             * @default false
             */
            allow_source?: boolean;
            /** Commit */
            commit: string;
            /** Context Hash */
            context_hash: string;
        };
        /** ChatConsentPreview */
        ChatConsentPreview: {
            /**
             * Allow Source
             * @default false
             */
            allow_source?: boolean;
            /** Commit */
            commit: string;
            /** Consent Id */
            consent_id?: string | null;
            /** Context Hash */
            context_hash: string;
            /** Files */
            files: string[];
            /**
             * Limits
             * @default Mỗi câu hỏi dùng tối đa 5 file và 16 KiB trích đoạn đã được duyệt.
             */
            limits?: string;
            /**
             * Provider
             * @default AI
             */
            provider?: string;
        };
        /** ChatContext */
        ChatContext: {
            /**
             * Archived
             * @default false
             */
            archived?: boolean;
            /** Commit */
            commit?: string | null;
            /**
             * Files Read
             * @default 0
             */
            files_read?: number;
            /** Job Id */
            job_id?: string | null;
            /** Latest Commit */
            latest_commit?: string | null;
            /**
             * Partial
             * @default true
             */
            partial?: boolean;
            /**
             * Ready
             * @default false
             */
            ready?: boolean;
        };
        /** ChatEvidence */
        ChatEvidence: {
            /** Commit */
            commit: string;
            /** Id */
            id: string;
            /** Line End */
            line_end: number;
            /** Line Start */
            line_start: number;
            /** Path */
            path: string;
        };
        /** ChatMessage */
        ChatMessage: {
            answer?: components["schemas"]["ChatAnswer"] | null;
            /** Created At */
            created_at: string;
            /** Error Code */
            error_code?: string | null;
            /** Evidence */
            evidence?: components["schemas"]["ChatEvidence"][];
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /** Question */
            question: string;
            /**
             * Status
             * @enum {string}
             */
            status: "queued" | "running" | "completed" | "failed";
            /** Technical */
            technical?: {
                [key: string]: unknown;
            };
        };
        /** ChatSend */
        ChatSend: {
            /**
             * Consent Id
             * Format: uuid
             */
            consent_id: string;
            /** Idempotency Key */
            idempotency_key: string;
            /** Question */
            question: string;
        };
        /** ChatThread */
        ChatThread: {
            /** Commit */
            commit: string;
            /** Created At */
            created_at: string;
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /**
             * Legacy
             * @default false
             */
            legacy?: boolean;
            /** Title */
            title: string;
        };
        /** ChatThreadInput */
        ChatThreadInput: {
            /** Commit */
            commit: string;
            /** Idempotency Key */
            idempotency_key: string;
        };
        /** ChatbotGuide */
        ChatbotGuide: {
            /** Introduction */
            introduction: string;
            /** Limitations */
            limitations: string[];
            /** Model */
            model: string;
            /**
             * Schema Version
             * @default 1.0.0
             * @constant
             */
            schema_version?: "1.0.0";
            /** Topics */
            topics: components["schemas"]["HelpTopic"][];
        };
        /** ClassifiedReference */
        ClassifiedReference: {
            /**
             * Category
             * @enum {string}
             */
            category: "builtin" | "stdlib";
            /**
             * Kind
             * @enum {string}
             */
            kind: "call" | "import";
            /**
             * Line
             * @default 1
             */
            line?: number;
            /** Path */
            path: string;
            /** Reference */
            reference: string;
        };
        /** CommitAreaSummary */
        CommitAreaSummary: {
            /**
             * Added
             * @default 0
             */
            added?: number;
            /** Area */
            area: string;
            /**
             * Deleted
             * @default 0
             */
            deleted?: number;
            /** File Count */
            file_count: number;
            /**
             * Modified
             * @default 0
             */
            modified?: number;
        };
        /** CommitAuthorView */
        CommitAuthorView: {
            /**
             * Attribution
             * @enum {string}
             */
            attribution: "owner_mapped" | "profile_link" | "github_unlinked";
            /** Avatar Url */
            avatar_url?: string | null;
            /** Committer Login */
            committer_login?: string | null;
            /** Display Name */
            display_name: string;
            /** Github Login */
            github_login?: string | null;
            /** Role */
            role?: ("owner" | "member") | null;
            /** User Id */
            user_id?: string | null;
        };
        /** CommitBatchEntry */
        CommitBatchEntry: {
            author: components["schemas"]["CommitAuthorView"];
            /**
             * Date
             * @default
             */
            date?: string;
            /** Message */
            message: string;
            /** Sha */
            sha: string;
        };
        /** CommitChange */
        CommitChange: {
            /** Added Lines */
            added_lines?: number | null;
            /**
             * Change
             * @enum {string}
             */
            change: "added" | "modified" | "deleted";
            /** Changed Symbols */
            changed_symbols?: components["schemas"]["ChangedSymbol"][];
            /** Diff Excerpt */
            diff_excerpt?: string[];
            /**
             * Diff Truncated
             * @default false
             */
            diff_truncated?: boolean;
            /** Direct Dependents */
            direct_dependents?: string[];
            /**
             * Direct Impact Count
             * @default 0
             */
            direct_impact_count?: number;
            /** Indirect Chains */
            indirect_chains?: {
                [key: string]: string[];
            };
            /** Indirect Dependents */
            indirect_dependents?: string[];
            /**
             * Indirect Impact Count
             * @default 0
             */
            indirect_impact_count?: number;
            /** Path */
            path: string;
            /** Removed Lines */
            removed_lines?: number | null;
            /**
             * Semantic Impact
             * @default functional
             * @enum {string}
             */
            semantic_impact?: "functional" | "observational" | "cosmetic";
            /** Semantic Reason */
            semantic_reason?: string | null;
        };
        /** CommitDigestAiGenerate */
        CommitDigestAiGenerate: {
            /**
             * Allow Excerpt Egress
             * @default false
             */
            allow_excerpt_egress?: boolean;
            /**
             * Allow Metadata Egress
             * @default false
             */
            allow_metadata_egress?: boolean;
            /** Context Hash */
            context_hash: string;
            /** Idempotency Key */
            idempotency_key: string;
        };
        /** CommitDigestAiPreview */
        CommitDigestAiPreview: {
            /** Bytes */
            bytes: number;
            /** Context Hash */
            context_hash: string;
            /** Files */
            files?: string[];
            /** Limitations */
            limitations?: string[];
            /** Model */
            model: string;
            /**
             * Notification Id
             * Format: uuid
             */
            notification_id: string;
            /** Provider */
            provider: string;
            /**
             * Schema Version
             * @default 1.0.0
             * @constant
             */
            schema_version?: "1.0.0";
        };
        /** CommitDigestAiSummary */
        CommitDigestAiSummary: {
            /** Ai Request Id */
            ai_request_id?: string | null;
            /** Attention Areas */
            attention_areas?: string[];
            /** Created At */
            created_at: string;
            /** Evidence Paths */
            evidence_paths?: string[];
            /** Headline */
            headline: string;
            /** Limitations */
            limitations?: string[];
            /** Model */
            model: string;
            /** Provider */
            provider: string;
            /**
             * Schema Version
             * @default 1.0.0
             * @constant
             */
            schema_version?: "1.0.0";
            /** Suggested Checks */
            suggested_checks?: string[];
            /** What Changed */
            what_changed: string[];
        };
        /** CommitImpact */
        CommitImpact: {
            /** Base */
            base: string | null;
            /** Changes */
            changes: components["schemas"]["CommitChange"][];
            diagram: components["schemas"]["DiagramDocument"];
            /** Edge Facts */
            edge_facts?: components["schemas"]["ImpactEdgeFact"][];
            /** Evidence */
            evidence: components["schemas"]["GraphEvidence"][];
            /** First Parent */
            first_parent: boolean;
            /** Hub Paths */
            hub_paths?: components["schemas"]["ImpactHub"][];
            impact: components["schemas"]["ImpactSummary"];
            /** Impacted Files */
            impacted_files?: components["schemas"]["ImpactedFileDetail"][];
            /** Limitations */
            limitations: string[];
            /** Merge Commit */
            merge_commit: boolean;
            /** Repository Url */
            repository_url: string;
            /**
             * Schema Version
             * @default 1.0.0
             * @constant
             */
            schema_version?: "1.0.0";
            /** Source Roots */
            source_roots?: string[];
            /** Target */
            target: string;
            /** Unresolved Clues */
            unresolved_clues?: components["schemas"]["UnresolvedClue"][];
        };
        /** CommitImpactLink */
        CommitImpactLink: {
            /**
             * Impact Strength
             * @default medium
             * @enum {string}
             */
            impact_strength?: "high" | "medium" | "low";
            /**
             * Is Test
             * @default false
             */
            is_test?: boolean;
            /**
             * Reason
             * @default
             */
            reason?: string;
            /**
             * Relation
             * @enum {string}
             */
            relation: "direct" | "indirect";
            /** Source Path */
            source_path: string;
            /** Target Path */
            target_path: string;
        };
        /** CommitImpactTeamStatus */
        CommitImpactTeamStatus: {
            /** Affected Members */
            affected_members?: components["schemas"]["AffectedMemberView"][];
            my_ack?: components["schemas"]["ImpactAckView"] | null;
            /** My Watch Paths */
            my_watch_paths?: string[];
            /**
             * Project Id
             * Format: uuid
             */
            project_id: string;
            /**
             * Schema Version
             * @default 1.0.0
             * @constant
             */
            schema_version?: "1.0.0";
            /** Target Commit */
            target_commit: string;
            /**
             * Unaffected Member Count
             * @default 0
             */
            unaffected_member_count?: number;
        };
        /** CommitNotificationItem */
        CommitNotificationItem: {
            /** Affected Members */
            affected_members?: components["schemas"]["AffectedMemberView"][];
            ai_summary?: components["schemas"]["CommitDigestAiSummary"] | null;
            /**
             * Authored By Me
             * @default false
             */
            authored_by_me?: boolean;
            /** Authors */
            authors: components["schemas"]["CommitAuthorView"][];
            /** Base Commit */
            base_commit?: string | null;
            /** Branch */
            branch: string;
            /** Commit Count */
            commit_count: number;
            /** Commits */
            commits: components["schemas"]["CommitBatchEntry"][];
            /**
             * Created At
             * Format: date-time
             */
            created_at: string;
            /** Cross Service Reasons */
            cross_service_reasons?: string[];
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /** Matched Impact Files */
            matched_impact_files?: string[];
            /** Matched Reason */
            matched_reason?: ("direct_change" | "impact_propagation") | null;
            /** Matched Strength */
            matched_strength?: ("high" | "medium" | "low") | null;
            /** Matched Watch Paths */
            matched_watch_paths?: string[];
            my_ack?: components["schemas"]["ImpactAckView"] | null;
            /**
             * Project Id
             * Format: uuid
             */
            project_id: string;
            /** Project Title */
            project_title: string;
            /** Read At */
            read_at?: string | null;
            /** Repository Url */
            repository_url: string;
            summary: components["schemas"]["CommitNotificationSummary"];
            /** Target Commit */
            target_commit: string;
            /**
             * Touches My Scope
             * @default false
             */
            touches_my_scope?: boolean;
            /**
             * Your Role
             * @enum {string}
             */
            your_role: "owner" | "member";
        };
        /** CommitNotificationPage */
        CommitNotificationPage: {
            /** Items */
            items: components["schemas"]["CommitNotificationItem"][];
            /** Next Cursor */
            next_cursor?: string | null;
            /**
             * Schema Version
             * @default 1.0.0
             * @constant
             */
            schema_version?: "1.0.0";
        };
        /** CommitNotificationSummary */
        CommitNotificationSummary: {
            /** Areas */
            areas?: components["schemas"]["CommitAreaSummary"][];
            /**
             * Changed File Count
             * @default 0
             */
            changed_file_count?: number;
            /** Changed Paths */
            changed_paths?: string[];
            /**
             * Coverage Status
             * @default metadata_only
             * @enum {string}
             */
            coverage_status?: "complete" | "partial" | "metadata_only";
            /** Cross Service Scopes */
            cross_service_scopes?: components["schemas"]["CrossServiceScopeSummary"][];
            /**
             * Direct Impact Count
             * @default 0
             */
            direct_impact_count?: number;
            /** Direct Impact Paths */
            direct_impact_paths?: string[];
            /** High Impact Paths */
            high_impact_paths?: string[];
            /** Impact Links */
            impact_links?: components["schemas"]["CommitImpactLink"][];
            /**
             * Indirect Impact Count
             * @default 0
             */
            indirect_impact_count?: number;
            /** Indirect Impact Paths */
            indirect_impact_paths?: string[];
            /** Limitations */
            limitations?: string[];
            /** Medium Impact Paths */
            medium_impact_paths?: string[];
            /** Source Roots */
            source_roots?: string[];
            /** Top Symbols */
            top_symbols?: components["schemas"]["CommitSymbolHighlight"][];
            /** Total Added Lines */
            total_added_lines?: number | null;
            /** Total Removed Lines */
            total_removed_lines?: number | null;
            /**
             * Unresolved Clue Count
             * @default 0
             */
            unresolved_clue_count?: number;
        };
        /** CommitPair */
        CommitPair: {
            /** Base */
            base: string;
            /**
             * Schema Version
             * @default 1.0.0
             * @constant
             */
            schema_version?: "1.0.0";
            /** Target */
            target: string;
        };
        /** CommitServiceImpactOverview */
        CommitServiceImpactOverview: {
            ai_summary?: components["schemas"]["ServiceOverviewAiSummary"] | null;
            /**
             * Architecture Ready
             * @default false
             */
            architecture_ready?: boolean;
            /** Base Commit */
            base_commit?: string | null;
            /** Changed Services */
            changed_services?: components["schemas"]["ChangedServiceSummary"][];
            /** Context Hash */
            context_hash: string;
            /** Cross Service Impacts */
            cross_service_impacts?: components["schemas"]["CrossServiceImpactItem"][];
            /** Graph Edges */
            graph_edges?: components["schemas"]["ServiceImpactEdge"][];
            /** Graph Nodes */
            graph_nodes?: components["schemas"]["ServiceImpactNode"][];
            /** Limitations */
            limitations?: string[];
            /**
             * Schema Version
             * @default 1.0.0
             * @constant
             */
            schema_version?: "1.0.0";
            /** Service Ai Explanations */
            service_ai_explanations?: {
                [key: string]: components["schemas"]["ServiceDeepAiExplanation"];
            };
            /** Target Commit */
            target_commit: string;
            /** Unaffected Services */
            unaffected_services?: components["schemas"]["UnaffectedServiceItem"][];
        };
        /** CommitSymbolHighlight */
        CommitSymbolHighlight: {
            /**
             * Change
             * @enum {string}
             */
            change: "added" | "modified" | "deleted";
            /**
             * Kind
             * @enum {string}
             */
            kind: "function" | "class" | "method";
            /** Line Start */
            line_start?: number | null;
            /** Name */
            name: string;
            /** Path */
            path: string;
        };
        /** CoverageDiagnostics */
        CoverageDiagnostics: {
            /** Classified By Kind */
            classified_by_kind: {
                [key: string]: number;
            };
            /** Excluded Files */
            excluded_files?: string[];
            /** File Groups */
            file_groups: {
                [key: string]: string[];
            };
            /** Unresolved By Reason */
            unresolved_by_reason: {
                [key: string]: number;
            };
        };
        /** CrossServiceImpactItem */
        CrossServiceImpactItem: {
            /** Category */
            category: string;
            /**
             * Confidence
             * @default medium
             * @enum {string}
             */
            confidence?: "high" | "medium" | "low";
            /** Evidence Chain */
            evidence_chain?: string[];
            /** Evidence Paths */
            evidence_paths?: string[];
            /** Id */
            id: string;
            /** Label */
            label: string;
            /** Matched Endpoints */
            matched_endpoints?: string[];
            /** Owner Names */
            owner_names?: string[];
            /** Reasons */
            reasons?: string[];
            /** Related Changed Services */
            related_changed_services?: string[];
            /**
             * Role
             * @enum {string}
             */
            role: "caller" | "dependency";
            /**
             * Technology
             * @default
             */
            technology?: string;
            /** Watch Path */
            watch_path?: string | null;
        };
        /** CrossServiceScopeSummary */
        CrossServiceScopeSummary: {
            /**
             * Category
             * @default backend
             */
            category?: string;
            /**
             * Confidence
             * @default high
             * @enum {string}
             */
            confidence?: "high" | "medium" | "low";
            /** Evidence Paths */
            evidence_paths?: string[];
            /** Label */
            label: string;
            /** Reasons */
            reasons?: string[];
            /**
             * Role
             * @default caller
             * @enum {string}
             */
            role?: "caller" | "dependency";
            /** Watch Path */
            watch_path?: string | null;
        };
        /** CsrfToken */
        CsrfToken: {
            /**
             * Schema Version
             * @default 1.0.0
             * @constant
             */
            schema_version?: "1.0.0";
            /** Token */
            token: string;
        };
        /** CurrentUser */
        CurrentUser: {
            /** Display Name */
            display_name: string;
            /**
             * Email
             * Format: email
             */
            email: string;
            /** Github Avatar Url */
            github_avatar_url?: string | null;
            /** Github Login */
            github_login?: string | null;
            /** Github User Id */
            github_user_id?: number | null;
            /**
             * Github Verified
             * @default false
             */
            github_verified?: boolean;
            /** Id */
            id: string;
            /**
             * Schema Version
             * @default 1.0.0
             * @constant
             */
            schema_version?: "1.0.0";
            /** Verified */
            verified: boolean;
        };
        /** Dashboard */
        Dashboard: {
            /** Ai Statuses */
            ai_statuses: {
                [key: string]: number;
            };
            /** Daily Runs */
            daily_runs: {
                [key: string]: number;
            };
            /**
             * Expires At
             * Format: date-time
             */
            expires_at: string;
            /**
             * Export Limit
             * @default 10000
             */
            export_limit?: number;
            filters: components["schemas"]["ReportFilter"];
            /** Known Actual Micro Usd */
            known_actual_micro_usd: number | null;
            /** Limitations */
            limitations: string[];
            /** Project Count */
            project_count: number;
            /** Reservation Micro Usd */
            reservation_micro_usd: number;
            /**
             * Schema Version
             * @default 1.0.0
             * @constant
             */
            schema_version?: "1.0.0";
            /**
             * Snapshot Id
             * Format: uuid
             */
            snapshot_id: string;
            /** Static Statuses */
            static_statuses: {
                [key: string]: number;
            };
            /** Stored Rows */
            stored_rows: number;
            /** Total Runs */
            total_runs: number;
            /** Unknown Actual Count */
            unknown_actual_count: number;
        };
        /** DashboardQuery */
        DashboardQuery: {
            /** End */
            end?: string | null;
            /** Project Id */
            project_id?: string | null;
            /** Start */
            start?: string | null;
            /** Status */
            status?: ("queued" | "running" | "completed" | "failed" | "interrupted") | null;
            /**
             * Timezone
             * @default UTC
             */
            timezone?: string;
        };
        /** DiagramCamera */
        DiagramCamera: {
            /**
             * X
             * @default 0
             */
            x?: number;
            /**
             * Y
             * @default 0
             */
            y?: number;
            /**
             * Zoom
             * @default 1
             */
            zoom?: number;
        };
        /** DiagramDocument */
        DiagramDocument: {
            /** Commit */
            commit: string;
            /** Config Digest */
            config_digest: string;
            coverage?: components["schemas"]["GraphCoverage"] | null;
            /** Edges */
            edges: components["schemas"]["DiagramEdge"][];
            /**
             * Flow Kind
             * @enum {string}
             */
            flow_kind: "containment" | "module_dependencies" | "static_calls" | "architecture";
            /**
             * Layout Engine
             * @default pending
             * @enum {string}
             */
            layout_engine?: "pending" | "archify" | "simple";
            /**
             * Layout Version
             * @default archify-fe63737a/2
             */
            layout_version?: string;
            /** Limitations */
            limitations?: string[];
            /**
             * Mode
             * @enum {string}
             */
            mode: "structure" | "architecture" | "dependencies";
            /** Nodes */
            nodes: components["schemas"]["DiagramNode"][];
            /** Repository Url */
            repository_url: string;
            /**
             * Schema Version
             * @default 1.0.0
             * @constant
             */
            schema_version?: "1.0.0";
            /**
             * Scope
             * @default
             */
            scope?: string;
            /** Steps */
            steps?: components["schemas"]["DiagramStep"][];
            /** Title */
            title: string;
            /** Total Edges */
            total_edges: number;
            /** Total Nodes */
            total_nodes: number;
            /**
             * Truncated
             * @default false
             */
            truncated?: boolean;
            view_query?: components["schemas"]["DiagramQuery"] | null;
        };
        /** DiagramEdge */
        DiagramEdge: {
            /** Evidence */
            evidence?: components["schemas"]["GraphEvidence"][];
            /** Id */
            id: string;
            /**
             * Kind
             * @enum {string}
             */
            kind: "contains" | "imports" | "calls" | "interaction";
            /** Label */
            label?: string | null;
            /** Label At */
            label_at?: [
                number,
                number
            ] | null;
            /** Points */
            points?: [
                number,
                number
            ][];
            /** Source */
            source: string;
            /** Target */
            target: string;
            /**
             * Weight
             * @default 1
             */
            weight?: number;
        };
        /** DiagramNode */
        DiagramNode: {
            /** Component Type */
            component_type?: string | null;
            /** Evidence */
            evidence?: components["schemas"]["GraphEvidence"][];
            /**
             * Height
             * @default 72
             */
            height?: number;
            /** Id */
            id: string;
            /**
             * Kind
             * @enum {string}
             */
            kind: "repository" | "directory" | "file" | "symlink" | "submodule" | "module" | "function" | "class" | "method" | "component";
            /** Label */
            label: string;
            /**
             * Member Count
             * @default 0
             */
            member_count?: number;
            /** Members */
            members?: string[];
            /** Parent */
            parent?: string | null;
            /** Path */
            path: string;
            /** Role */
            role?: string | null;
            /**
             * Width
             * @default 200
             */
            width?: number;
            /**
             * X
             * @default 0
             */
            x?: number;
            /**
             * Y
             * @default 0
             */
            y?: number;
        };
        /** DiagramQuery */
        DiagramQuery: {
            /**
             * Depth
             * @default 2
             */
            depth?: number;
            /**
             * Direction
             * @default both
             * @enum {string}
             */
            direction?: "both" | "dependencies" | "dependents";
            /** Expanded */
            expanded?: string[];
            /**
             * Focus
             * @default
             */
            focus?: string;
            /**
             * Mode
             * @default structure
             * @enum {string}
             */
            mode?: "structure" | "architecture" | "dependencies";
            /**
             * Orientation
             * @default down
             * @enum {string}
             */
            orientation?: "down" | "right";
            /**
             * Relation
             * @default imports
             * @enum {string}
             */
            relation?: "imports" | "calls";
            /**
             * Scope
             * @default
             */
            scope?: string;
            /**
             * Search
             * @default
             */
            search?: string;
        };
        /** DiagramState */
        DiagramState: {
            camera?: components["schemas"]["DiagramCamera"] | null;
            query: components["schemas"]["DiagramQuery"];
            /**
             * Selected
             * @default
             */
            selected?: string;
            /**
             * Version
             * @default 0
             */
            version?: number;
        };
        /** DiagramStateInput */
        DiagramStateInput: {
            camera?: components["schemas"]["DiagramCamera"] | null;
            query: components["schemas"]["DiagramQuery"];
            /**
             * Selected
             * @default
             */
            selected?: string;
            /**
             * Version
             * @default 0
             */
            version?: number;
        };
        /** DiagramStep */
        DiagramStep: {
            /** Description */
            description: string;
            /** Edge Ids */
            edge_ids: string[];
            /** Node Ids */
            node_ids: string[];
            /** Title */
            title: string;
        };
        /** DirectoryEntry */
        DirectoryEntry: {
            /** Files Inside */
            files_inside?: number | null;
            /** Kind */
            kind: string;
            /** Name */
            name: string;
            /** Path */
            path: string;
        };
        /** DirectoryPage */
        DirectoryPage: {
            /** Commit */
            commit: string;
            /**
             * Complete
             * @default true
             */
            complete?: boolean;
            /** Entries */
            entries: components["schemas"]["DirectoryEntry"][];
            /** Hidden Count */
            hidden_count: number;
            /** Next Cursor */
            next_cursor?: string | null;
            /** Path */
            path: string;
            /** Total */
            total: number;
        };
        /** DurableRunExport */
        DurableRunExport: {
            /** Ai Requests */
            ai_requests: components["schemas"]["AiJob"][];
            /**
             * Exported At
             * Format: date-time
             */
            exported_at: string;
            payload: components["schemas"]["SavedRunReport"];
            /**
             * Report Kind
             * @default saved-web-run
             * @constant
             */
            report_kind?: "saved-web-run";
            /**
             * Schema Version
             * @default 1.0.0
             * @constant
             */
            schema_version?: "1.0.0";
        };
        /** EmailInput */
        EmailInput: {
            /**
             * Email
             * Format: email
             */
            email: string;
        };
        /** ErrorResponse */
        ErrorResponse: {
            /** Code */
            code: string;
            /** Message */
            message: string;
            /**
             * Schema Version
             * @default 1.0.0
             * @constant
             */
            schema_version?: "1.0.0";
        };
        /**
         * EvidenceBundle
         * @description Atomic domain unit for task 2.05; not a connection or database schema.
         */
        EvidenceBundle: {
            changes: components["schemas"]["ChangePayload"];
            evidence: components["schemas"]["EvidencePayload"];
            graph: components["schemas"]["GraphPayload"];
            identity: components["schemas"]["RunIdentity"];
            impact: components["schemas"]["ImpactPayload"];
        };
        /** EvidencePayload */
        EvidencePayload: {
            /** Items */
            items: components["schemas"]["StageEvidence"][];
        };
        /** EvidenceReference */
        EvidenceReference: {
            /** Commit */
            commit: string;
            /**
             * Excerpt
             * @default null
             */
            excerpt?: string | null;
            /** Id */
            id: string;
            /** Line End */
            line_end: number;
            /** Line Start */
            line_start: number;
            /** Path */
            path: string;
            /**
             * Schema Version
             * @default 1.0.0
             * @constant
             */
            schema_version?: "1.0.0";
            /**
             * Symbol
             * @default null
             */
            symbol?: string | null;
        };
        /** ExcerptRange */
        ExcerptRange: {
            /** End */
            end: number;
            /** Path */
            path: string;
            /** Start */
            start: number;
        };
        /** ExecutionPayload */
        ExecutionPayload: {
            /** Dispatched Test Ids */
            dispatched_test_ids: string[];
            identity: components["schemas"]["RunIdentity"];
            /** Manifest Id */
            manifest_id: string;
            /** Observations */
            observations: components["schemas"]["TestObservation"][];
            /**
             * Termination
             * @enum {string}
             */
            termination: "exited" | "timeout" | "cancelled" | "infrastructure_error" | "output_limit";
        };
        /** ExecutionResult */
        ExecutionResult: {
            /**
             * Detail
             * @default null
             */
            detail?: string | null;
            /**
             * Duration Seconds
             * @default null
             */
            duration_seconds?: number | null;
            /**
             * Outcome
             * @enum {string}
             */
            outcome: "passed" | "failed" | "skipped" | "error" | "not_run";
            /**
             * Schema Version
             * @default 1.0.0
             * @constant
             */
            schema_version?: "1.0.0";
            /** Test Id */
            test_id: string;
        };
        /** ExplorerEdge */
        ExplorerEdge: {
            evidence: components["schemas"]["GraphEvidence"];
            /** Id */
            id: string;
            /**
             * Kind
             * @enum {string}
             */
            kind: "contains" | "imports" | "calls";
            /** Source */
            source: string;
            /** Source Path */
            source_path: string;
            /** Target */
            target: string;
            /** Target Path */
            target_path: string;
        };
        /** ExplorerGraph */
        ExplorerGraph: {
            /** Classified References */
            classified_references?: components["schemas"]["ClassifiedReference"][];
            /** Commit */
            commit: string;
            /** Config Digest */
            config_digest: string;
            coverage: components["schemas"]["GraphCoverage"];
            /** Edges */
            edges: components["schemas"]["ExplorerEdge"][];
            /** Nodes */
            nodes: components["schemas"]["ExplorerNode"][];
            /** Overlay Digest */
            overlay_digest?: string | null;
            /** Repository Id */
            repository_id: string;
            /**
             * Schema Version
             * @default 1.0.0
             * @constant
             */
            schema_version?: "1.0.0";
            /** Unresolved */
            unresolved: components["schemas"]["UnresolvedRelation"][];
        };
        /** ExplorerNode */
        ExplorerNode: {
            evidence?: components["schemas"]["GraphEvidence"] | null;
            /** Id */
            id: string;
            /**
             * Kind
             * @enum {string}
             */
            kind: "directory" | "file" | "function" | "class" | "method";
            /** Label */
            label: string;
            /** Path */
            path: string;
            /** Symbol */
            symbol?: string | null;
        };
        /** FeatureMatch */
        FeatureMatch: {
            evidence: components["schemas"]["GraphEvidence"];
            /** Matched Terms */
            matched_terms: string[];
            /** Path */
            path: string;
            /** Score */
            score: number;
            /** Symbol */
            symbol?: string | null;
        };
        /** FeatureQuery */
        FeatureQuery: {
            /** Query */
            query: string;
            /**
             * Top K
             * @default 10
             */
            top_k?: number;
        };
        /** FeatureSearch */
        FeatureSearch: {
            /** Commit */
            commit: string;
            /** Config Digest */
            config_digest: string;
            /** Indexed Chunks */
            indexed_chunks: number;
            /** Items */
            items: components["schemas"]["FeatureMatch"][];
            /** Limitations */
            limitations: string[];
            /** Query */
            query: string;
            /** Repository Id */
            repository_id: string;
            /**
             * Retrieval Version
             * @default web-physical-lexical/1
             * @constant
             */
            retrieval_version?: "web-physical-lexical/1";
            /**
             * Schema Version
             * @default 1.0.0
             * @constant
             */
            schema_version?: "1.0.0";
            /**
             * Status
             * @enum {string}
             */
            status: "matched" | "no_evidence";
            /** Truncated */
            truncated: boolean;
        };
        /** FileCoverage */
        FileCoverage: {
            /** Limitations */
            limitations: string[];
            /** Path */
            path: string;
            /**
             * Status
             * @enum {string}
             */
            status: "completed" | "partial" | "file_only";
        };
        /** GithubOAuthStart */
        GithubOAuthStart: {
            /** Authorize Url */
            authorize_url: string;
            /**
             * Schema Version
             * @default 1.0.0
             * @constant
             */
            schema_version?: "1.0.0";
        };
        /** GraphCoverage */
        GraphCoverage: {
            /** Analyzed Files */
            analyzed_files: string[];
            diagnostics?: components["schemas"]["CoverageDiagnostics"] | null;
            /**
             * Status
             * @enum {string}
             */
            status: "complete" | "partial";
            /** Unparsed Files */
            unparsed_files: string[];
            /** Unsupported Files */
            unsupported_files: string[];
        };
        /** GraphDelta */
        GraphDelta: {
            /** Added Edges */
            added_edges: components["schemas"]["ExplorerEdge"][];
            /** Added Nodes */
            added_nodes: components["schemas"]["ExplorerNode"][];
            /** Base Commit */
            base_commit: string;
            /** Config Digest */
            config_digest: string;
            /** Limitations */
            limitations: string[];
            /** Removed Edges */
            removed_edges: components["schemas"]["ExplorerEdge"][];
            /** Removed Nodes */
            removed_nodes: components["schemas"]["ExplorerNode"][];
            /** Repository Id */
            repository_id: string;
            /** Retained Edge Count */
            retained_edge_count: number;
            /** Retained Node Count */
            retained_node_count: number;
            /** Target Commit */
            target_commit: string;
            /** Total Added Edges */
            total_added_edges: number;
            /** Total Added Nodes */
            total_added_nodes: number;
            /** Total Removed Edges */
            total_removed_edges: number;
            /** Total Removed Nodes */
            total_removed_nodes: number;
            /**
             * Truncated
             * @default false
             */
            truncated?: boolean;
        };
        /** GraphEvidence */
        GraphEvidence: {
            /** Commit */
            commit: string;
            /** Id */
            id: string;
            /**
             * Kind
             * @default source_range
             * @enum {string}
             */
            kind?: "metadata" | "source_range";
            /** Line End */
            line_end?: number | null;
            /** Line Start */
            line_start?: number | null;
            /** Overlay Digest */
            overlay_digest?: string | null;
            /** Path */
            path: string;
            /**
             * Source Kind
             * @default git
             * @enum {string}
             */
            source_kind?: "git" | "overlay";
        };
        /** GraphPayload */
        GraphPayload: {
            /**
             * Edge Direction
             * @default importer_to_importee
             * @constant
             */
            edge_direction?: "importer_to_importee";
            /** Edges */
            edges: components["schemas"]["StageEdge"][];
            /** Nodes */
            nodes: string[];
            snapshot: components["schemas"]["SnapshotIdentity"];
            /** Unresolved */
            unresolved: components["schemas"]["ImportLimitation"][];
        };
        /** GraphView */
        GraphView: {
            /** Commit */
            commit: string;
            /** Config Digest */
            config_digest: string;
            coverage: components["schemas"]["GraphCoverage"];
            /** Edges */
            edges: components["schemas"]["ExplorerEdge"][];
            /** Nodes */
            nodes: components["schemas"]["ExplorerNode"][];
            /** Repository Id */
            repository_id: string;
            /** Total Edges */
            total_edges: number;
            /** Total Nodes */
            total_nodes: number;
            /** Truncated */
            truncated: boolean;
        };
        /** HTTPValidationError */
        HTTPValidationError: {
            /** Detail */
            detail?: components["schemas"]["ValidationError"][];
        };
        /** HealthResponse */
        HealthResponse: {
            /**
             * Schema Version
             * @default 1.0.0
             * @constant
             */
            schema_version?: "1.0.0";
            /**
             * Scope
             * @default service_only
             * @constant
             */
            scope?: "service_only";
            /**
             * Service
             * @default smartregression-api
             * @constant
             */
            service?: "smartregression-api";
            /**
             * Status
             * @default ok
             * @constant
             */
            status?: "ok";
        };
        /** HelpTopic */
        HelpTopic: {
            /** Id */
            id: string;
            /** Route */
            route: string;
            /** Text */
            text: string;
            /** Title */
            title: string;
        };
        /** Hotspots */
        Hotspots: {
            /** Cross Module Edges */
            cross_module_edges: string[];
            /** Cycles */
            cycles: string[][];
            /** Fan In */
            fan_in: {
                [key: string]: number;
            };
            /** Fan Out */
            fan_out: {
                [key: string]: number;
            };
        };
        /** ImpactAckUpdate */
        ImpactAckUpdate: {
            /**
             * Note
             * @default
             */
            note?: string;
            /**
             * Status
             * @enum {string}
             */
            status: "verified_safe" | "needs_discussion";
        };
        /** ImpactAckView */
        ImpactAckView: {
            /** Display Name */
            display_name: string;
            /** Github Login */
            github_login?: string | null;
            /** Matched Watch Paths */
            matched_watch_paths?: string[];
            /**
             * Note
             * @default
             */
            note?: string;
            /**
             * Status
             * @enum {string}
             */
            status: "verified_safe" | "needs_discussion";
            /**
             * Updated At
             * Format: date-time
             */
            updated_at: string;
            /**
             * User Id
             * Format: uuid
             */
            user_id: string;
        };
        /** ImpactAiExplanation */
        ImpactAiExplanation: {
            /** Ai Request Id */
            ai_request_id?: string | null;
            /** Base Commit */
            base_commit?: string | null;
            /** Created At */
            created_at: string;
            /** Evidence Paths */
            evidence_paths?: string[];
            /** Impacted Path */
            impacted_path: string;
            /** Limitations */
            limitations?: string[];
            /** Model */
            model: string;
            /** Provider */
            provider: string;
            /**
             * Risk Assessment
             * @enum {string}
             */
            risk_assessment: "high" | "medium" | "low";
            /** Risk Reason */
            risk_reason: string;
            /** Role Summary */
            role_summary: string;
            /**
             * Schema Version
             * @default 1.0.0
             * @constant
             */
            schema_version?: "1.0.0";
            /** Source Path */
            source_path: string;
            /** Target Commit */
            target_commit: string;
            /** What To Test */
            what_to_test?: string[];
            /** Why Impacted */
            why_impacted: string;
        };
        /** ImpactAiExplanationList */
        ImpactAiExplanationList: {
            /** Items */
            items?: components["schemas"]["ImpactAiExplanation"][];
        };
        /** ImpactAiGenerateRequest */
        ImpactAiGenerateRequest: {
            /**
             * Allow Excerpt Egress
             * @default true
             */
            allow_excerpt_egress?: boolean;
            /**
             * Allow Metadata Egress
             * @default false
             */
            allow_metadata_egress?: boolean;
            /** Base */
            base?: string | null;
            /** Commit */
            commit: string;
            /** Context Hash */
            context_hash: string;
            /** Idempotency Key */
            idempotency_key: string;
            /** Impacted Path */
            impacted_path: string;
            /** Source Path */
            source_path: string;
        };
        /** ImpactAiPreview */
        ImpactAiPreview: {
            /** Bytes */
            bytes: number;
            /** Context Hash */
            context_hash: string;
            existing?: components["schemas"]["ImpactAiExplanation"] | null;
            /** Files */
            files?: string[];
            /** Limitations */
            limitations?: string[];
            /** Model */
            model: string;
            /** Provider */
            provider: string;
        };
        /** ImpactAiPreviewRequest */
        ImpactAiPreviewRequest: {
            /** Base */
            base?: string | null;
            /** Commit */
            commit: string;
            /** Impacted Path */
            impacted_path: string;
            /** Source Path */
            source_path: string;
        };
        /** ImpactCandidate */
        ImpactCandidate: {
            /** Changed Component Id */
            changed_component_id: string;
            /** Evidence Ids */
            evidence_ids?: string[];
            /**
             * Explanation
             * @default null
             */
            explanation?: string | null;
            /** Id */
            id: string;
            /** Path */
            path: string;
            /** Path Ids */
            path_ids: string[];
            /**
             * Relationship
             * @enum {string}
             */
            relationship: "changed" | "direct" | "indirect";
            /**
             * Symbol
             * @default null
             */
            symbol?: string | null;
        };
        /** ImpactCodeLine */
        ImpactCodeLine: {
            /**
             * Highlighted
             * @default false
             */
            highlighted?: boolean;
            /** Line */
            line: number;
            /** Text */
            text: string;
        };
        /** ImpactEdgeFact */
        ImpactEdgeFact: {
            /** Imported Symbols */
            imported_symbols?: string[];
            /** Line */
            line?: number | null;
            /**
             * Snippet
             * @default
             */
            snippet?: string;
            /** Source Path */
            source_path: string;
            /** Target Path */
            target_path: string;
        };
        /** ImpactFinding */
        ImpactFinding: {
            component: components["schemas"]["ChangedComponent"];
            /** Evidence Ids */
            evidence_ids: string[];
            /** Explanation */
            explanation: string;
            /** Id */
            id: string;
            /**
             * Schema Version
             * @default 1.0.0
             * @constant
             */
            schema_version?: "1.0.0";
        };
        /** ImpactHopStep */
        ImpactHopStep: {
            /** Explanation */
            explanation: string;
            /** From Path */
            from_path: string;
            /** Imported Symbols */
            imported_symbols?: string[];
            /**
             * Is Hub
             * @default false
             */
            is_hub?: boolean;
            /** Line */
            line?: number | null;
            /** Step */
            step: number;
            /** To Path */
            to_path: string;
        };
        /** ImpactHub */
        ImpactHub: {
            /** Dependent Count */
            dependent_count: number;
            /** Path */
            path: string;
            /** Role Label */
            role_label: string;
            /** Summary */
            summary: string;
        };
        /** ImpactPath */
        ImpactPath: {
            /** Changed Component Id */
            changed_component_id: string;
            /** Id */
            id: string;
            /** Nodes */
            nodes: string[];
        };
        /** ImpactPayload */
        ImpactPayload: {
            /** Candidates */
            candidates: components["schemas"]["ImpactCandidate"][];
            /** Paths */
            paths: components["schemas"]["ImpactPath"][];
            snapshot: components["schemas"]["SnapshotIdentity"];
        };
        /** ImpactSummary */
        ImpactSummary: {
            /** Changed */
            changed: string[];
            /** Counts */
            counts: {
                [key: string]: number;
            };
            coverage: components["schemas"]["GraphCoverage"];
            /** Denominator */
            denominator: number | null;
            /** Direct */
            direct: string[];
            /** Indirect */
            indirect: string[];
            /**
             * Interpretation
             * @default potential_static_impact
             * @constant
             */
            interpretation?: "potential_static_impact";
            /** Paths */
            paths: {
                [key: string]: string[];
            };
            /**
             * Paths Truncated
             * @default false
             */
            paths_truncated?: boolean;
            /** Percentages */
            percentages: {
                [key: string]: number | null;
            };
            /** Unknown Changed Count */
            unknown_changed_count: number;
            /** Unresolved Count */
            unresolved_count: number;
        };
        /** ImpactUsageSite */
        ImpactUsageSite: {
            /** Enclosing Scope */
            enclosing_scope?: string | null;
            /** Line */
            line: number;
            /** Snippet */
            snippet: string;
            /** Symbol */
            symbol: string;
        };
        /** ImpactedFileDetail */
        ImpactedFileDetail: {
            /** Distance */
            distance: number;
            /** Evidence Context */
            evidence_context?: components["schemas"]["ImpactCodeLine"][];
            /** Evidence Line */
            evidence_line?: number | null;
            /** Hop Steps */
            hop_steps?: components["schemas"]["ImpactHopStep"][];
            /**
             * Impact Strength
             * @enum {string}
             */
            impact_strength: "high" | "medium" | "low";
            /** Imported Symbols */
            imported_symbols?: string[];
            /**
             * Is Test
             * @default false
             */
            is_test?: boolean;
            /** Matched Changed Symbols */
            matched_changed_symbols?: string[];
            /** Path */
            path: string;
            /** Purpose Summary */
            purpose_summary: string;
            /** Reason Text */
            reason_text: string;
            /**
             * Relation
             * @enum {string}
             */
            relation: "direct" | "indirect";
            /** Role Category */
            role_category: string;
            /** Role Label */
            role_label: string;
            /** Source Changed Symbols */
            source_changed_symbols?: string[];
            /** Source Path */
            source_path: string;
            /** Suggested Check */
            suggested_check: string;
            /** Top Symbols */
            top_symbols?: string[];
            /** Usage Lines */
            usage_lines?: components["schemas"]["ImpactUsageSite"][];
            /** Via Hub */
            via_hub?: string | null;
        };
        /** ImportLimitation */
        ImportLimitation: {
            /** Kind */
            kind: string;
            /** Reason */
            reason: string;
            /** Reference */
            reference: string;
            /** Source Path */
            source_path: string;
        };
        /** InventoryPayload */
        InventoryPayload: {
            /**
             * Completeness
             * @enum {string}
             */
            completeness: "complete" | "partial";
            /**
             * Framework
             * @constant
             */
            framework: "pytest";
            snapshot: components["schemas"]["SnapshotIdentity"];
            /** Test Ids */
            test_ids: string[];
        };
        /** InviteAcceptInput */
        InviteAcceptInput: {
            /** Github Profile */
            github_profile?: string | null;
            /** Invite Id */
            invite_id?: string | null;
            /** Token */
            token?: string | null;
        };
        /** InviteAcceptResult */
        InviteAcceptResult: {
            /** Github Login */
            github_login?: string | null;
            /**
             * Project Id
             * Format: uuid
             */
            project_id: string;
            /** Project Title */
            project_title: string;
            /**
             * Role
             * @enum {string}
             */
            role: "owner" | "member";
            /**
             * Schema Version
             * @default 1.0.0
             * @constant
             */
            schema_version?: "1.0.0";
        };
        /** Login */
        Login: {
            /**
             * Email
             * Format: email
             */
            email: string;
            /**
             * Password
             * Format: password
             */
            password: string;
        };
        /** MemberWatchPathsUpdate */
        MemberWatchPathsUpdate: {
            /** Paths */
            paths?: string[];
        };
        /** MessageCreate */
        MessageCreate: {
            /**
             * Action
             * @default chat
             * @enum {string}
             */
            action?: "chat" | "overview" | "changes";
            /**
             * Allow Excerpt Egress
             * @default false
             */
            allow_excerpt_egress?: boolean;
            /**
             * Allow Metadata Egress
             * @default false
             */
            allow_metadata_egress?: boolean;
            /**
             * Allow Model Fallback
             * @default false
             */
            allow_model_fallback?: boolean;
            /** Excerpts */
            excerpts?: components["schemas"]["ExcerptRange"][];
            /** Idempotency Key */
            idempotency_key: string;
            /** Question */
            question: string;
            /**
             * Use Llm
             * @default false
             */
            use_llm?: boolean;
        };
        /** MetadataCheck */
        MetadataCheck: {
            /**
             * Created At
             * Format: date-time
             */
            created_at: string;
            /** Error Code */
            error_code?: string | null;
            /** Finished At */
            finished_at?: string | null;
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /**
             * Status
             * @enum {string}
             */
            status: "queued" | "running" | "completed" | "failed";
        };
        /** NarrativeEvidence */
        NarrativeEvidence: {
            /**
             * Change
             * @default null
             */
            change?: string | null;
            /**
             * Explanation
             * @default null
             */
            explanation?: string | null;
            /** Id */
            id: string;
            /**
             * Imports
             * @default null
             */
            imports?: string | null;
            /** Path */
            path: string;
            /**
             * Relationship
             * @default null
             */
            relationship?: string | null;
            /**
             * Symbol
             * @default null
             */
            symbol?: string | null;
        };
        /** NarrativeResult */
        NarrativeResult: {
            /** @default null */
            data?: components["schemas"]["RepositoryExplanation"] | null;
            /**
             * Error Code
             * @default null
             */
            error_code?: ("provider_auth" | "provider_permission" | "provider_configuration" | "provider_quota" | "provider_rate_limit" | "provider_timeout" | "provider_transport" | "provider_unavailable" | "provider_refusal" | "provider_empty" | "provider_truncated" | "provider_invalid_output" | "provider_budget") | null;
            /**
             * Model
             * @default null
             */
            model?: string | null;
            /**
             * Prompt Sha256
             * @default null
             */
            prompt_sha256?: string | null;
            /**
             * Reason
             * @default null
             */
            reason?: string | null;
            /**
             * Status
             * @enum {string}
             */
            status: "not_run" | "completed" | "failed";
            /** @default null */
            usage?: components["schemas"]["ProviderUsage"] | null;
        };
        /** Note */
        Note: {
            /** Archived */
            archived: boolean;
            /**
             * Body
             * @default
             */
            body?: string;
            /** Commit */
            commit: string;
            /**
             * Created At
             * Format: date-time
             */
            created_at: string;
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /**
             * Kind
             * @default note
             * @enum {string}
             */
            kind?: "note" | "pin";
            /** Path */
            path: string;
            /** Stale */
            stale?: boolean | null;
            /** Title */
            title: string;
            /**
             * Updated At
             * Format: date-time
             */
            updated_at: string;
            /** Version */
            version: number;
        };
        /** NoteCreate */
        NoteCreate: {
            /**
             * Body
             * @default
             */
            body?: string;
            /** Commit */
            commit: string;
            /**
             * Kind
             * @default note
             * @enum {string}
             */
            kind?: "note" | "pin";
            /** Path */
            path: string;
            /** Title */
            title: string;
        };
        /** NotePage */
        NotePage: {
            /** Items */
            items: components["schemas"]["Note"][];
            /** Next Cursor */
            next_cursor?: string | null;
        };
        /** NoteUpdate */
        NoteUpdate: {
            /**
             * Archived
             * @default false
             */
            archived?: boolean;
            /**
             * Body
             * @default
             */
            body?: string;
            /** Title */
            title: string;
            /** Version */
            version: number;
        };
        /** PasswordChange */
        PasswordChange: {
            /**
             * Current Password
             * Format: password
             */
            current_password: string;
            /**
             * Password
             * Format: password
             */
            password: string;
        };
        /** PasswordReset */
        PasswordReset: {
            /**
             * Password
             * Format: password
             */
            password: string;
            /**
             * Token
             * Format: password
             */
            token: string;
        };
        /** PendingInviteView */
        PendingInviteView: {
            /**
             * Created At
             * Format: date-time
             */
            created_at: string;
            /**
             * Expires At
             * Format: date-time
             */
            expires_at: string;
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /** Owner Display Name */
            owner_display_name: string;
            /**
             * Project Id
             * Format: uuid
             */
            project_id: string;
            /** Project Title */
            project_title: string;
            /** Repository Url */
            repository_url: string;
        };
        /** ProfileUpdate */
        ProfileUpdate: {
            /** Display Name */
            display_name: string;
            /** Github Profile */
            github_profile?: string | null;
        };
        /** Project */
        Project: {
            /**
             * Access Role
             * @default owner
             * @enum {string}
             */
            access_role?: "owner" | "member";
            /** Archived */
            archived: boolean;
            /**
             * Created At
             * Format: date-time
             */
            created_at: string;
            /**
             * Deleted
             * @default false
             */
            deleted?: boolean;
            /** Description */
            description: string;
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /** Owner Display Name */
            owner_display_name?: string | null;
            /**
             * Repository Locked
             * @default false
             */
            repository_locked?: boolean;
            /** Repository Url */
            repository_url: string;
            /**
             * Schema Version
             * @default 1.0.0
             * @constant
             */
            schema_version?: "1.0.0";
            /** Title */
            title: string;
            /**
             * Updated At
             * Format: date-time
             */
            updated_at: string;
            /** Version */
            version: number;
        };
        /** ProjectCreate */
        ProjectCreate: {
            /**
             * Description
             * @default
             */
            description?: string;
            /** Repository Url */
            repository_url: string;
            /** Title */
            title: string;
        };
        /** ProjectInvite */
        ProjectInvite: {
            /** Accepted At */
            accepted_at?: string | null;
            /**
             * Created At
             * Format: date-time
             */
            created_at: string;
            /**
             * Expires At
             * Format: date-time
             */
            expires_at: string;
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /** Invited Email */
            invited_email?: string | null;
            /**
             * Project Id
             * Format: uuid
             */
            project_id: string;
            /**
             * Status
             * @enum {string}
             */
            status: "pending" | "accepted" | "revoked" | "expired";
        };
        /** ProjectInviteCreate */
        ProjectInviteCreate: {
            /** Invited Email */
            invited_email?: string | null;
        };
        /** ProjectInviteCreated */
        ProjectInviteCreated: {
            invite: components["schemas"]["ProjectInvite"];
            /** Invite Path */
            invite_path: string;
            /** Invite Token */
            invite_token: string;
            /**
             * Schema Version
             * @default 1.0.0
             * @constant
             */
            schema_version?: "1.0.0";
        };
        /** ProjectMember */
        ProjectMember: {
            /** Display Name */
            display_name: string;
            /** Email */
            email?: string | null;
            /** Github Avatar Url */
            github_avatar_url?: string | null;
            /** Github Login */
            github_login?: string | null;
            /**
             * Github Source
             * @default unlinked
             * @enum {string}
             */
            github_source?: "owner_mapped" | "profile_link" | "unlinked";
            /** Github User Id */
            github_user_id?: number | null;
            /**
             * Joined At
             * Format: date-time
             */
            joined_at: string;
            /**
             * Role
             * @enum {string}
             */
            role: "owner" | "member";
            /**
             * User Id
             * Format: uuid
             */
            user_id: string;
            /** Watch Paths */
            watch_paths?: string[];
        };
        /** ProjectMemberGithubUpdate */
        ProjectMemberGithubUpdate: {
            /** Github Profile */
            github_profile: string;
        };
        /** ProjectMemberList */
        ProjectMemberList: {
            /** Items */
            items: components["schemas"]["ProjectMember"][];
            /**
             * Project Id
             * Format: uuid
             */
            project_id: string;
            /**
             * Schema Version
             * @default 1.0.0
             * @constant
             */
            schema_version?: "1.0.0";
            /**
             * Your Role
             * @enum {string}
             */
            your_role: "owner" | "member";
        };
        /** ProjectPage */
        ProjectPage: {
            /** Items */
            items: components["schemas"]["Project"][];
            /** Next Cursor */
            next_cursor?: string | null;
        };
        /** ProjectUpdate */
        ProjectUpdate: {
            /**
             * Description
             * @default
             */
            description?: string;
            /** Repository Url */
            repository_url?: string | null;
            /** Title */
            title: string;
            /** Version */
            version: number;
        };
        /** ProjectVersion */
        ProjectVersion: {
            /** Version */
            version: number;
        };
        /**
         * PromptContext
         * @description Authorized text supplied by application, never interpreted as policy.
         */
        PromptContext: {
            reference: components["schemas"]["RetrievalItem"];
            /** Text */
            text: string;
        };
        /** ProposalProvenance */
        ProposalProvenance: {
            /** Configuration Id */
            configuration_id: string;
            /** Context Sha256 */
            context_sha256: string;
            /** Evidence Sha256 */
            evidence_sha256: string;
            identity: components["schemas"]["RunIdentity"];
            /** Inventory Sha256 */
            inventory_sha256: string;
            /** Model */
            model: string;
            /** Prompt Version */
            prompt_version: string;
            /** Provider */
            provider: string;
        };
        /** ProposalRequest */
        ProposalRequest: {
            /** Context */
            context: components["schemas"]["PromptContext"][];
            evidence: components["schemas"]["EvidencePayload"];
            inventory: components["schemas"]["InventoryPayload"];
            provenance: components["schemas"]["ProposalProvenance"];
            retrieval: components["schemas"]["RetrievalPayload"];
            /**
             * Schema Version
             * @constant
             */
            schema_version: "3.0.0";
        };
        /** ProviderResult */
        ProviderResult: {
            /**
             * Actual Model Version
             * @default null
             */
            actual_model_version?: string | null;
            /**
             * Attempts
             * @default 0
             */
            attempts?: number;
            /** @default null */
            data?: components["schemas"]["TestProposal"] | null;
            /**
             * Error Code
             * @default null
             */
            error_code?: ("provider_auth" | "provider_permission" | "provider_configuration" | "provider_quota" | "provider_rate_limit" | "provider_timeout" | "provider_transport" | "provider_unavailable" | "provider_refusal" | "provider_empty" | "provider_truncated" | "provider_invalid_output" | "provider_budget") | null;
            /** @default null */
            provenance?: components["schemas"]["ProposalProvenance"] | null;
            /**
             * Reason
             * @default null
             */
            reason?: string | null;
            /**
             * Status
             * @enum {string}
             */
            status: "not_run" | "completed" | "failed";
            /** @default null */
            usage?: components["schemas"]["ProviderUsage"] | null;
        };
        /** ProviderUsage */
        ProviderUsage: {
            /**
             * Cost Usd
             * @default null
             */
            cost_usd?: number | null;
            /**
             * Duration Seconds
             * @default null
             */
            duration_seconds?: number | null;
            /**
             * Input Tokens
             * @default null
             */
            input_tokens?: number | null;
            /**
             * Output Tokens
             * @default null
             */
            output_tokens?: number | null;
            /**
             * Thinking Tokens
             * @default null
             */
            thinking_tokens?: number | null;
            /**
             * Total Tokens
             * @default null
             */
            total_tokens?: number | null;
        };
        /** ReadingGuide */
        ReadingGuide: {
            /** Commit */
            commit: string;
            /** Config Digest */
            config_digest: string;
            /**
             * Entrypoint Status
             * @enum {string}
             */
            entrypoint_status: "observed" | "unknown";
            /** Limitations */
            limitations: string[];
            /** Repository Id */
            repository_id: string;
            /**
             * Schema Version
             * @default 1.0.0
             * @constant
             */
            schema_version?: "1.0.0";
            /** Steps */
            steps: components["schemas"]["ReadingStep"][];
        };
        /** ReadingStep */
        ReadingStep: {
            /**
             * Category
             * @enum {string}
             */
            category: "entrypoint" | "module" | "data" | "tests";
            evidence: components["schemas"]["GraphEvidence"];
            /** Path */
            path: string;
            /** Reason */
            reason: string;
        };
        /** Registration */
        Registration: {
            /** Display Name */
            display_name: string;
            /**
             * Email
             * Format: email
             */
            email: string;
            /** Github Profile */
            github_profile?: string | null;
            /**
             * Password
             * Format: password
             */
            password: string;
        };
        /** ReportFilter */
        ReportFilter: {
            /**
             * As Of
             * Format: date-time
             */
            as_of: string;
            /**
             * End
             * Format: date-time
             */
            end: string;
            /** Project Id */
            project_id?: string | null;
            /**
             * Start
             * Format: date-time
             */
            start: string;
            /** Status */
            status?: ("queued" | "running" | "completed" | "failed" | "interrupted") | null;
            /** Timezone */
            timezone: string;
        };
        /** RepositoryAnalysisRequest */
        RepositoryAnalysisRequest: {
            /**
             * Allow Metadata Egress
             * @default false
             */
            allow_metadata_egress?: boolean;
            /** Base */
            base: string;
            /**
             * Question
             * @default Giải thích cấu trúc dự án và ảnh hưởng của các file thay đổi.
             */
            question?: string;
            /** Repository Url */
            repository_url: string;
            /** Target */
            target: string;
            /**
             * Use Llm
             * @default true
             */
            use_llm?: boolean;
        };
        /** RepositoryAnalysisResponse */
        RepositoryAnalysisResponse: {
            /**
             * Execution Status
             * @default not_run
             * @constant
             */
            execution_status?: "not_run";
            /** Files */
            files: string[];
            /** Limitations */
            limitations: string[];
            narrative: components["schemas"]["NarrativeResult"];
            /** Narrative Evidence */
            narrative_evidence: components["schemas"]["NarrativeEvidence"][];
            report: components["schemas"]["StageAnalysisReport"];
            repository: components["schemas"]["RepositoryOverview"];
            /**
             * Schema Version
             * @default 1.0.0
             * @constant
             */
            schema_version?: "1.0.0";
            /**
             * Selection Status
             * @default not_run
             * @constant
             */
            selection_status?: "not_run";
        };
        /** RepositoryCommit */
        RepositoryCommit: {
            /**
             * Author Avatar Url
             * @default null
             */
            author_avatar_url?: string | null;
            /**
             * Author Github Id
             * @default null
             */
            author_github_id?: number | null;
            /**
             * Author Login
             * @default null
             */
            author_login?: string | null;
            /**
             * Author Name
             * @default null
             */
            author_name?: string | null;
            /**
             * Committer Login
             * @default null
             */
            committer_login?: string | null;
            /** Date */
            date: string;
            /** Message */
            message: string;
            /** Parents */
            parents?: string[];
            /** Sha */
            sha: string;
        };
        /** RepositoryExplanation */
        RepositoryExplanation: {
            /** Findings */
            findings: components["schemas"]["RepositoryFinding"][];
            /** Limitations */
            limitations: string[];
            /** Summary */
            summary: string;
        };
        /** RepositoryFinding */
        RepositoryFinding: {
            /** Evidence Ids */
            evidence_ids: string[];
            /** Explanation */
            explanation: string;
            /** Path */
            path: string;
        };
        /** RepositoryJob */
        RepositoryJob: {
            /** Base */
            base: string | null;
            /** Commit */
            commit: string;
            /** Created At */
            created_at?: string | null;
            /** Error Code */
            error_code?: string | null;
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /**
             * Operation
             * @enum {string}
             */
            operation: "index" | "changes";
            /** Phase */
            phase: string;
            /**
             * Processed
             * @default 0
             */
            processed?: number;
            /**
             * Project Id
             * Format: uuid
             */
            project_id: string;
            /** Result */
            result?: {
                [key: string]: unknown;
            } | null;
            /**
             * Status
             * @enum {string}
             */
            status: "queued" | "reading" | "parsing" | "summarizing" | "completed" | "partial" | "interrupted" | "failed";
            /**
             * Total
             * @default 0
             */
            total?: number;
        };
        /** RepositoryJobInput */
        RepositoryJobInput: {
            /** Base */
            base?: string | null;
            /** Commit */
            commit?: string | null;
            /** Idempotency Key */
            idempotency_key: string;
            /**
             * Operation
             * @default index
             * @enum {string}
             */
            operation?: "index" | "changes";
        };
        /** RepositoryJobPage */
        RepositoryJobPage: {
            /** Items */
            items: components["schemas"]["RepositoryJob"][];
            /** Next Cursor */
            next_cursor?: string | null;
        };
        /** RepositoryLookup */
        RepositoryLookup: {
            /** Repository Url */
            repository_url: string;
        };
        /** RepositoryOverview */
        RepositoryOverview: {
            /** Commits */
            commits: components["schemas"]["RepositoryCommit"][];
            /** Default Branch */
            default_branch: string;
            /** Full Name */
            full_name: string;
            /** Open Pull Requests */
            open_pull_requests?: components["schemas"]["RepositoryPullRequest"][];
            /** Repository Url */
            repository_url: string;
            /**
             * Schema Version
             * @default 1.0.0
             * @constant
             */
            schema_version?: "1.0.0";
        };
        /** RepositoryPullRequest */
        RepositoryPullRequest: {
            /**
             * Author Avatar Url
             * @default null
             */
            author_avatar_url?: string | null;
            /**
             * Author Login
             * @default null
             */
            author_login?: string | null;
            /** Base Ref */
            base_ref: string;
            /** Base Sha */
            base_sha: string;
            /**
             * Draft
             * @default false
             */
            draft?: boolean;
            /** Head Ref */
            head_ref: string;
            /** Head Sha */
            head_sha: string;
            /**
             * Html Url
             * @default null
             */
            html_url?: string | null;
            /** Number */
            number: number;
            /** Title */
            title: string;
            /**
             * Updated At
             * @default
             */
            updated_at?: string;
        };
        /**
         * RepositoryReportExport
         * @description Portable offline report; export time is not the analysis execution time.
         */
        RepositoryReportExport: {
            /**
             * Exported At
             * Format: date-time
             */
            exported_at: string;
            payload: components["schemas"]["RepositoryAnalysisResponse"];
            /**
             * Report Kind
             * @default repository-analysis
             * @constant
             */
            report_kind?: "repository-analysis";
            /**
             * Schema Version
             * @default 1.0.0
             * @constant
             */
            schema_version?: "1.0.0";
        };
        /** RepositorySyncStatus */
        RepositorySyncStatus: {
            /**
             * Automatic
             * @default false
             */
            automatic?: boolean;
            /**
             * Cache Status
             * @default empty
             * @enum {string}
             */
            cache_status?: "empty" | "fresh" | "stale";
            check?: components["schemas"]["MetadataCheck"] | null;
            /** Error Code */
            error_code?: string | null;
            /** Last Checked At */
            last_checked_at?: string | null;
            /** Last Success At */
            last_success_at?: string | null;
            /** Next Check At */
            next_check_at?: string | null;
            /**
             * Paused
             * @default false
             */
            paused?: boolean;
            /** Prepared Commit */
            prepared_commit?: string | null;
            read_job?: components["schemas"]["RepositoryJob"] | null;
            repository?: components["schemas"]["RepositoryOverview"] | null;
            /** Retry At */
            retry_at?: string | null;
            /**
             * Token Configured
             * @default false
             */
            token_configured?: boolean;
            /**
             * Worker Available
             * @default false
             */
            worker_available?: boolean;
        };
        /** RepositoryTree */
        RepositoryTree: {
            /** Commit */
            commit: string;
            /** Entries */
            entries: components["schemas"]["RepositoryTreeEntry"][];
            /** Repository Url */
            repository_url: string;
            /**
             * Schema Version
             * @default 1.0.0
             * @constant
             */
            schema_version?: "1.0.0";
            /** Tree Sha */
            tree_sha: string;
        };
        /** RepositoryTreeEntry */
        RepositoryTreeEntry: {
            /** Blob Sha */
            blob_sha?: string | null;
            /** Git Mode */
            git_mode?: ("040000" | "100644" | "100755" | "120000" | "160000") | null;
            /**
             * Kind
             * @enum {string}
             */
            kind: "directory" | "file" | "symlink" | "submodule";
            /** Path */
            path: string;
            /** Size */
            size?: number | null;
        };
        /** RepositoryTreeRequest */
        RepositoryTreeRequest: {
            /** Commit */
            commit: string;
            /** Repository Url */
            repository_url: string;
        };
        /** RepositoryWatch */
        RepositoryWatch: {
            /** Automatic */
            automatic: boolean;
            /** Branch */
            branch: string;
            /** Checked At */
            checked_at: string | null;
            /** Error Code */
            error_code: string | null;
            /** Interval Seconds */
            interval_seconds: number;
            /** Last Commit */
            last_commit: string;
            /**
             * Next Check At
             * Format: date-time
             */
            next_check_at: string;
            /** Paths */
            paths: string[];
            /** Pending */
            pending: boolean;
            /**
             * Schema Version
             * @default 1.0.0
             * @constant
             */
            schema_version?: "1.0.0";
            /** Version */
            version: number;
        };
        /** RetrievalItem */
        RetrievalItem: {
            /** Configuration Id */
            configuration_id: string;
            /** Content Sha256 */
            content_sha256: string;
            /** Id */
            id: string;
            /** Index Id */
            index_id: string;
            location: components["schemas"]["SourceLocation"];
            /** Path */
            path: string;
            /** Rank */
            rank: number;
            /**
             * Score
             * @default null
             */
            score?: number | null;
            snapshot: components["schemas"]["SnapshotIdentity"];
        };
        /** RetrievalPayload */
        RetrievalPayload: {
            /** Items */
            items: components["schemas"]["RetrievalItem"][];
            /** Sources */
            sources: components["schemas"]["RetrievalSource"][];
        };
        /** RetrievalSource */
        RetrievalSource: {
            /** Configuration Id */
            configuration_id: string;
            /** Index Id */
            index_id: string;
            snapshot: components["schemas"]["SnapshotIdentity"];
        };
        /** ReviewItem */
        ReviewItem: {
            /** Path */
            path: string;
            /** Reason */
            reason: string;
            /**
             * Symbol
             * @default null
             */
            symbol?: string | null;
            /**
             * Tier
             * @enum {integer}
             */
            tier: 1 | 2 | 3;
        };
        /** ReviewPayload */
        ReviewPayload: {
            /** Candidates */
            candidates: components["schemas"]["ReviewItem"][];
            /** Rule Version */
            rule_version: string;
            snapshot: components["schemas"]["SnapshotIdentity"];
        };
        /** RunCreate */
        RunCreate: {
            /** Base */
            base: string;
            /** Idempotency Key */
            idempotency_key: string;
            /** Target */
            target: string;
        };
        /** RunIdentity */
        RunIdentity: {
            base: components["schemas"]["SnapshotIdentity"];
            /**
             * Comparison Mode
             * @constant
             */
            comparison_mode: "direct_two_tree";
            /** Repository Id */
            repository_id: string;
            /** Run Id */
            run_id: string;
            target: components["schemas"]["SnapshotIdentity"];
        };
        /** RunPage */
        RunPage: {
            /** Items */
            items: components["schemas"]["WebRun"][];
            /** Next Cursor */
            next_cursor?: string | null;
        };
        /** SavedRunReport */
        SavedRunReport: {
            payload: components["schemas"]["RepositoryAnalysisResponse"];
            run: components["schemas"]["WebRun"];
            /**
             * Schema Version
             * @default 1.0.0
             * @constant
             */
            schema_version?: "1.0.0";
        };
        /** Scenario */
        Scenario: {
            /**
             * Analysis Kind
             * @enum {string}
             */
            analysis_kind: "static_overlay" | "hypothesis";
            /** Baseline */
            baseline: string;
            /** Config Digest */
            config_digest: string;
            /**
             * Created At
             * Format: date-time
             */
            created_at: string;
            delta: components["schemas"]["GraphDelta"] | null;
            graph: components["schemas"]["ExplorerGraph"] | null;
            /**
             * Id
             * Format: uuid
             */
            id: string;
            impact: components["schemas"]["ImpactSummary"] | null;
            /** Input */
            input: string;
            /** Input Digest */
            input_digest: string;
            /** Limitations */
            limitations: string[];
            /**
             * Mode
             * @enum {string}
             */
            mode: "code" | "diff" | "description";
            narrative: components["schemas"]["NarrativeResult"];
            /** Path */
            path: string;
            /**
             * Project Id
             * Format: uuid
             */
            project_id: string;
            /**
             * Schema Version
             * @default 1.0.0
             * @constant
             */
            schema_version?: "1.0.0";
            /** Title */
            title: string;
        };
        /** ScenarioCompareInput */
        ScenarioCompareInput: {
            /**
             * Left
             * Format: uuid
             */
            left: string;
            /**
             * Right
             * Format: uuid
             */
            right: string;
        };
        /** ScenarioComparison */
        ScenarioComparison: {
            /** Added Affected */
            added_affected: string[];
            /** Baseline */
            baseline: string;
            /**
             * Comparison Kind
             * @default static_overlays
             * @enum {string}
             */
            comparison_kind?: "static_overlays" | "hypotheses";
            /** Config Digest */
            config_digest: string;
            graph_delta: components["schemas"]["GraphDelta"] | null;
            /**
             * Interpretation
             * @default no_safety_ranking
             * @constant
             */
            interpretation?: "no_safety_ranking";
            /**
             * Left
             * Format: uuid
             */
            left: string;
            /** Removed Affected */
            removed_affected: string[];
            /** Retained Affected */
            retained_affected: string[];
            /**
             * Right
             * Format: uuid
             */
            right: string;
            /** Unresolved Left */
            unresolved_left: number | null;
            /** Unresolved Right */
            unresolved_right: number | null;
        };
        /** ScenarioCreate */
        ScenarioCreate: {
            /** Baseline */
            baseline: string;
            /** Idempotency Key */
            idempotency_key: string;
            /** Input */
            input: string;
            /**
             * Mode
             * @enum {string}
             */
            mode: "code" | "diff" | "description";
            /** Path */
            path: string;
            /** Title */
            title: string;
        };
        /** ScenarioExport */
        ScenarioExport: {
            /** Ai Requests */
            ai_requests: components["schemas"]["AiJob"][];
            /**
             * Exported At
             * Format: date-time
             */
            exported_at: string;
            payload: components["schemas"]["Scenario"];
            /**
             * Report Kind
             * @default saved-scenario
             * @constant
             */
            report_kind?: "saved-scenario";
            /**
             * Schema Version
             * @default 1.0.0
             * @constant
             */
            schema_version?: "1.0.0";
        };
        /** ScenarioView */
        ScenarioView: {
            /** Added Edge Count */
            added_edge_count: number | null;
            /** Added Node Count */
            added_node_count: number | null;
            /** Added Symbols */
            added_symbols: string[];
            /**
             * Analysis Kind
             * @enum {string}
             */
            analysis_kind: "static_overlay" | "hypothesis";
            /** Baseline */
            baseline: string;
            /** Config Digest */
            config_digest: string;
            /**
             * Created At
             * Format: date-time
             */
            created_at: string;
            /**
             * Id
             * Format: uuid
             */
            id: string;
            impact: components["schemas"]["ImpactSummary"] | null;
            /** Input Digest */
            input_digest: string;
            /** Limitations */
            limitations: string[];
            /**
             * Mode
             * @enum {string}
             */
            mode: "code" | "diff" | "description";
            /** Path */
            path: string;
            /**
             * Project Id
             * Format: uuid
             */
            project_id: string;
            /** Removed Edge Count */
            removed_edge_count: number | null;
            /** Removed Node Count */
            removed_node_count: number | null;
            /** Removed Symbols */
            removed_symbols: string[];
            /** Title */
            title: string;
        };
        /** ScenarioViewPage */
        ScenarioViewPage: {
            /** Items */
            items: components["schemas"]["ScenarioView"][];
            /** Next Cursor */
            next_cursor?: string | null;
        };
        /** ScopeImpact */
        ScopeImpact: {
            /** Chain */
            chain: string[];
            /** Evidence */
            evidence: components["schemas"]["GraphEvidence"][];
            /** Path */
            path: string;
            /**
             * Relationship
             * @enum {string}
             */
            relationship: "changed" | "direct" | "indirect";
        };
        /** SelectionManifest */
        SelectionManifest: {
            /** Configuration Id */
            configuration_id: string;
            identity: components["schemas"]["RunIdentity"];
            inventory: components["schemas"]["InventoryPayload"];
            /** Inventory Sha256 */
            inventory_sha256: string;
            /** Manifest Id */
            manifest_id: string;
            /**
             * Mode
             * @enum {string}
             */
            mode: "hybrid" | "dependency_fallback" | "full_suite" | "no_tests";
            /** Not Selected */
            not_selected: string[];
            /**
             * Policy Version
             * @constant
             */
            policy_version: "s1-selection-v1";
            /** Reason */
            reason: string;
            /** Selected */
            selected: string[];
        };
        /** ServiceAiItem */
        ServiceAiItem: {
            /** Impact Summary */
            impact_summary: string;
            /** Service Label */
            service_label: string;
            /** What Changed */
            what_changed: string;
            /**
             * Who Should Care
             * @default
             */
            who_should_care?: string;
        };
        /** ServiceDeepAiExplanation */
        ServiceDeepAiExplanation: {
            /** Ai Request Id */
            ai_request_id?: string | null;
            /** Base Commit */
            base_commit?: string | null;
            /** Created At */
            created_at: string;
            /** Headline */
            headline: string;
            /** Impact Detail */
            impact_detail: string;
            /** Limitations */
            limitations?: string[];
            /** Model */
            model: string;
            /**
             * Overall Risk
             * @enum {string}
             */
            overall_risk: "high" | "medium" | "low";
            /** Provider */
            provider: string;
            /** Recommended Checks */
            recommended_checks?: string[];
            /**
             * Schema Version
             * @default 1.0.0
             * @constant
             */
            schema_version?: "1.0.0";
            /** Service Id */
            service_id: string;
            /** Service Label */
            service_label: string;
            /** Target Commit */
            target_commit: string;
            /** What Changed */
            what_changed: string;
            /**
             * Who Should Care
             * @default
             */
            who_should_care?: string;
        };
        /** ServiceDeepAiRequest */
        ServiceDeepAiRequest: {
            /** Base */
            base?: string | null;
            /** Commit */
            commit: string;
            /**
             * Force
             * @default false
             */
            force?: boolean;
            /** Idempotency Key */
            idempotency_key: string;
            /** Service Id */
            service_id: string;
        };
        /** ServiceImpactEdge */
        ServiceImpactEdge: {
            /**
             * Confidence
             * @default medium
             * @enum {string}
             */
            confidence?: "high" | "medium" | "low";
            /** Id */
            id: string;
            /**
             * Protocol
             * @default
             */
            protocol?: string;
            /**
             * Relation
             * @enum {string}
             */
            relation: "calls_changed" | "used_by_changed" | "changed_to_changed";
            /** Source */
            source: string;
            /** Target */
            target: string;
        };
        /** ServiceImpactNode */
        ServiceImpactNode: {
            /** Category */
            category: string;
            /**
             * Changed File Count
             * @default 0
             */
            changed_file_count?: number;
            /**
             * Direct Impact Count
             * @default 0
             */
            direct_impact_count?: number;
            /** Id */
            id: string;
            /**
             * Indirect Impact Count
             * @default 0
             */
            indirect_impact_count?: number;
            /** Label */
            label: string;
            /** Owner Names */
            owner_names?: string[];
            /**
             * Status
             * @enum {string}
             */
            status: "changed" | "caller" | "dependency";
            /**
             * Technology
             * @default
             */
            technology?: string;
            /** Watch Path */
            watch_path?: string | null;
        };
        /** ServiceInteraction */
        ServiceInteraction: {
            /**
             * Caller Fn
             * @default
             */
            caller_fn?: string;
            /** Fields Read */
            fields_read?: string[];
            /** Fields Sent */
            fields_sent?: string[];
            /** Line */
            line?: number | null;
            /** Operation */
            operation: string;
            /**
             * Source Path
             * @default
             */
            source_path?: string;
            /** Summary */
            summary: string;
            /**
             * Target
             * @default
             */
            target?: string;
        };
        /** ServiceOverviewAiRequest */
        ServiceOverviewAiRequest: {
            /** Base */
            base?: string | null;
            /** Commit */
            commit: string;
            /** Idempotency Key */
            idempotency_key: string;
        };
        /** ServiceOverviewAiSummary */
        ServiceOverviewAiSummary: {
            /** Ai Request Id */
            ai_request_id?: string | null;
            /** Base Commit */
            base_commit?: string | null;
            /** Created At */
            created_at: string;
            /** Headline */
            headline: string;
            /** Limitations */
            limitations?: string[];
            /** Model */
            model: string;
            /**
             * Overall Risk
             * @enum {string}
             */
            overall_risk: "high" | "medium" | "low";
            /** Provider */
            provider: string;
            /** Recommended Checks */
            recommended_checks?: string[];
            /** Risk Reason */
            risk_reason: string;
            /**
             * Schema Version
             * @default 1.0.0
             * @constant
             */
            schema_version?: "1.0.0";
            /** Service Summaries */
            service_summaries?: components["schemas"]["ServiceAiItem"][];
            /** Target Commit */
            target_commit: string;
        };
        /** SnapshotIdentity */
        SnapshotIdentity: {
            /** Commit */
            commit: string;
            /** Repository Id */
            repository_id: string;
            /** Snapshot Id */
            snapshot_id: string | null;
        };
        /** SnapshotInfo */
        SnapshotInfo: {
            /** Commit */
            commit: string;
            /** Config Digest */
            config_digest: string;
            coverage: components["schemas"]["GraphCoverage"];
            /** Excluded Count */
            excluded_count: number;
            /** Total Edges */
            total_edges: number;
            /** Total Nodes */
            total_nodes: number;
            /** Tree Entries */
            tree_entries: number;
        };
        /** SnapshotPayload */
        SnapshotPayload: {
            base: components["schemas"]["SnapshotIdentity"];
            target: components["schemas"]["SnapshotIdentity"];
        };
        /** SnapshotRequest */
        SnapshotRequest: {
            /** Commit */
            commit: string;
        };
        /** SourceLocation */
        SourceLocation: {
            /** Line End */
            line_end: number;
            /** Line Start */
            line_start: number;
        };
        /** SourceRange */
        SourceRange: {
            /** Commit */
            commit: string;
            /** Content */
            content: string;
            /** Line End */
            line_end: number;
            /** Line Start */
            line_start: number;
            /** Overlay Digest */
            overlay_digest?: string | null;
            /** Path */
            path: string;
            /**
             * Source Kind
             * @default git
             * @enum {string}
             */
            source_kind?: "git" | "overlay";
        };
        /** StageAnalysisReport */
        StageAnalysisReport: {
            /**
             * Analysis Duration Seconds
             * @default null
             */
            analysis_duration_seconds?: number | null;
            /**
             * Analysis Status
             * @enum {string}
             */
            analysis_status: "not_implemented" | "not_run" | "completed" | "partial" | "failed";
            /**
             * Data Kind
             * @enum {string}
             */
            data_kind: "demo" | "real";
            identity: components["schemas"]["RunIdentity"];
            /**
             * Llm Cost Usd
             * @default null
             */
            llm_cost_usd?: number | null;
            /** Report Id */
            report_id: string;
            /**
             * Schema Version
             * @constant
             */
            schema_version: "2.0.0";
            stages: components["schemas"]["AnalysisStages"];
        };
        /** StageComponent */
        StageComponent: {
            /** @default null */
            base_location?: components["schemas"]["SourceLocation"] | null;
            /**
             * Change
             * @enum {string}
             */
            change: "added" | "modified" | "deleted" | "renamed";
            /** Id */
            id: string;
            /**
             * Kind
             * @enum {string}
             */
            kind: "file" | "module" | "class" | "function" | "method";
            /** Path */
            path: string;
            /**
             * Previous Path
             * @default null
             */
            previous_path?: string | null;
            /** Reason */
            reason: string;
            /**
             * Symbol
             * @default null
             */
            symbol?: string | null;
            /** @default null */
            target_location?: components["schemas"]["SourceLocation"] | null;
        };
        /** StageEdge */
        StageEdge: {
            /** Kind */
            kind: string;
            /** Source */
            source: string;
            /** Target */
            target: string;
        };
        /** StageEvidence */
        StageEvidence: {
            /**
             * Excerpt
             * @default null
             */
            excerpt?: string | null;
            /** Id */
            id: string;
            location: components["schemas"]["SourceLocation"];
            /** Path */
            path: string;
            /**
             * Resolution
             * @default unverified
             * @enum {string}
             */
            resolution?: "unverified" | "resolved" | "missing" | "mismatched";
            snapshot: components["schemas"]["SnapshotIdentity"];
            /**
             * Support
             * @default unverified
             * @enum {string}
             */
            support?: "unverified" | "supported" | "unsupported";
            /**
             * Symbol
             * @default null
             */
            symbol?: string | null;
            /**
             * Verification Reason
             * @default null
             */
            verification_reason?: string | null;
        };
        /** StageIssue */
        StageIssue: {
            /** Code */
            code: string;
            /**
             * Path
             * @default null
             */
            path?: string | null;
        };
        /** StageResult[ChangePayload] */
        StageResult_ChangePayload_: {
            /** @default null */
            data?: components["schemas"]["ChangePayload"] | null;
            /**
             * Error Code
             * @default null
             */
            error_code?: string | null;
            /** Limitations */
            limitations?: components["schemas"]["StageIssue"][];
            /**
             * Reason
             * @default null
             */
            reason?: string | null;
            /**
             * Status
             * @enum {string}
             */
            status: "not_implemented" | "not_run" | "completed" | "partial" | "failed";
        };
        /** StageResult[EvidencePayload] */
        StageResult_EvidencePayload_: {
            /** @default null */
            data?: components["schemas"]["EvidencePayload"] | null;
            /**
             * Error Code
             * @default null
             */
            error_code?: string | null;
            /** Limitations */
            limitations?: components["schemas"]["StageIssue"][];
            /**
             * Reason
             * @default null
             */
            reason?: string | null;
            /**
             * Status
             * @enum {string}
             */
            status: "not_implemented" | "not_run" | "completed" | "partial" | "failed";
        };
        /** StageResult[ExecutionPayload] */
        StageResult_ExecutionPayload_: {
            /** @default null */
            data?: components["schemas"]["ExecutionPayload"] | null;
            /**
             * Error Code
             * @default null
             */
            error_code?: string | null;
            /** Limitations */
            limitations?: components["schemas"]["StageIssue"][];
            /**
             * Reason
             * @default null
             */
            reason?: string | null;
            /**
             * Status
             * @enum {string}
             */
            status: "not_implemented" | "not_run" | "completed" | "partial" | "failed";
        };
        /** StageResult[GraphPayload] */
        StageResult_GraphPayload_: {
            /** @default null */
            data?: components["schemas"]["GraphPayload"] | null;
            /**
             * Error Code
             * @default null
             */
            error_code?: string | null;
            /** Limitations */
            limitations?: components["schemas"]["StageIssue"][];
            /**
             * Reason
             * @default null
             */
            reason?: string | null;
            /**
             * Status
             * @enum {string}
             */
            status: "not_implemented" | "not_run" | "completed" | "partial" | "failed";
        };
        /** StageResult[ImpactPayload] */
        StageResult_ImpactPayload_: {
            /** @default null */
            data?: components["schemas"]["ImpactPayload"] | null;
            /**
             * Error Code
             * @default null
             */
            error_code?: string | null;
            /** Limitations */
            limitations?: components["schemas"]["StageIssue"][];
            /**
             * Reason
             * @default null
             */
            reason?: string | null;
            /**
             * Status
             * @enum {string}
             */
            status: "not_implemented" | "not_run" | "completed" | "partial" | "failed";
        };
        /** StageResult[InventoryPayload] */
        StageResult_InventoryPayload_: {
            /** @default null */
            data?: components["schemas"]["InventoryPayload"] | null;
            /**
             * Error Code
             * @default null
             */
            error_code?: string | null;
            /** Limitations */
            limitations?: components["schemas"]["StageIssue"][];
            /**
             * Reason
             * @default null
             */
            reason?: string | null;
            /**
             * Status
             * @enum {string}
             */
            status: "not_implemented" | "not_run" | "completed" | "partial" | "failed";
        };
        /** StageResult[RetrievalPayload] */
        StageResult_RetrievalPayload_: {
            /** @default null */
            data?: components["schemas"]["RetrievalPayload"] | null;
            /**
             * Error Code
             * @default null
             */
            error_code?: string | null;
            /** Limitations */
            limitations?: components["schemas"]["StageIssue"][];
            /**
             * Reason
             * @default null
             */
            reason?: string | null;
            /**
             * Status
             * @enum {string}
             */
            status: "not_implemented" | "not_run" | "completed" | "partial" | "failed";
        };
        /** StageResult[ReviewPayload] */
        StageResult_ReviewPayload_: {
            /** @default null */
            data?: components["schemas"]["ReviewPayload"] | null;
            /**
             * Error Code
             * @default null
             */
            error_code?: string | null;
            /** Limitations */
            limitations?: components["schemas"]["StageIssue"][];
            /**
             * Reason
             * @default null
             */
            reason?: string | null;
            /**
             * Status
             * @enum {string}
             */
            status: "not_implemented" | "not_run" | "completed" | "partial" | "failed";
        };
        /** StageResult[SelectionManifest] */
        StageResult_SelectionManifest_: {
            /** @default null */
            data?: components["schemas"]["SelectionManifest"] | null;
            /**
             * Error Code
             * @default null
             */
            error_code?: string | null;
            /** Limitations */
            limitations?: components["schemas"]["StageIssue"][];
            /**
             * Reason
             * @default null
             */
            reason?: string | null;
            /**
             * Status
             * @enum {string}
             */
            status: "not_implemented" | "not_run" | "completed" | "partial" | "failed";
        };
        /** StageResult[SnapshotPayload] */
        StageResult_SnapshotPayload_: {
            /** @default null */
            data?: components["schemas"]["SnapshotPayload"] | null;
            /**
             * Error Code
             * @default null
             */
            error_code?: string | null;
            /** Limitations */
            limitations?: components["schemas"]["StageIssue"][];
            /**
             * Reason
             * @default null
             */
            reason?: string | null;
            /**
             * Status
             * @enum {string}
             */
            status: "not_implemented" | "not_run" | "completed" | "partial" | "failed";
        };
        /** SystemArchitectureView */
        SystemArchitectureView: {
            /**
             * Analyzer Version
             * @default
             */
            analyzer_version?: string;
            /** Current Commit */
            current_commit?: string | null;
            /**
             * Default Branch
             * @default
             */
            default_branch?: string;
            document?: components["schemas"]["SystemDocument"] | null;
            job?: components["schemas"]["SystemJob"] | null;
            /**
             * Update Available
             * @default false
             */
            update_available?: boolean;
        };
        /** SystemComponent */
        SystemComponent: {
            /**
             * Assessment
             * @default observed
             * @enum {string}
             */
            assessment?: "observed" | "documented" | "inferred";
            /**
             * Basis
             * @enum {string}
             */
            basis: "source" | "configuration" | "documentation";
            /**
             * Category
             * @enum {string}
             */
            category: "frontend" | "backend" | "database" | "security" | "external" | "infrastructure" | "worker" | "messaging" | "library" | "tooling" | "mobile" | "cli" | "pipeline" | "documentation" | "other";
            /**
             * Environment
             * @default application
             */
            environment?: string;
            /** Evidence Ids */
            evidence_ids: string[];
            /** Exposed Endpoints */
            exposed_endpoints?: string[];
            /** Group Id */
            group_id: string;
            /** Id */
            id: string;
            /** Label */
            label: string;
            /** Role */
            role: string;
            /**
             * Subsystem Id
             * @default
             */
            subsystem_id?: string;
            /** Technology */
            technology: string;
            /**
             * Unit Kind
             * @default logical
             * @enum {string}
             */
            unit_kind?: "application" | "package" | "logical" | "resource" | "external";
        };
        /** SystemContext */
        SystemContext: {
            /** Bytes */
            bytes: number;
            /** Commit */
            commit: string;
            /** Context Hash */
            context_hash: string;
            /**
             * Expires At
             * @default
             */
            expires_at?: string;
            /** Files */
            files?: {
                [key: string]: unknown;
            }[];
            /**
             * Generation Limit
             * @default 10
             */
            generation_limit?: number;
            /** Limitations */
            limitations: string[];
            /** Packets */
            packets: components["schemas"]["SystemExcerpt"][][];
            /**
             * Preview Id
             * @default
             */
            preview_id?: string;
            /**
             * Provider
             * @default AI
             */
            provider?: string;
            /**
             * Scope
             * @default
             */
            scope?: string;
        };
        /** SystemCoverage */
        SystemCoverage: {
            /**
             * Ast Files
             * @default 0
             */
            ast_files?: number;
            /** Eligible Files */
            eligible_files: number;
            /** Indexed Files */
            indexed_files: number;
            /**
             * Inventory Complete
             * @default true
             */
            inventory_complete?: boolean;
            /** Inventory Entries */
            inventory_entries: number;
            /** Limitations */
            limitations?: string[];
            /**
             * Partial
             * @default false
             */
            partial?: boolean;
            /** Read Files */
            read_files?: number | null;
            /** Skipped */
            skipped?: {
                [key: string]: number;
            };
            /** Unresolved */
            unresolved?: string[];
            /** Unsupported Files */
            unsupported_files?: string[];
        };
        /** SystemDocument */
        SystemDocument: {
            /**
             * Ai Complete
             * @default true
             */
            ai_complete?: boolean;
            /**
             * Analyzer Version
             * @default
             */
            analyzer_version?: string;
            /**
             * Artifact Kind
             * @default system_architecture
             * @constant
             */
            artifact_kind?: "system_architecture";
            /** Commit */
            commit: string;
            /** Components */
            components: components["schemas"]["SystemComponent"][];
            /**
             * Context Hash
             * @default
             */
            context_hash?: string;
            coverage: components["schemas"]["SystemCoverage"];
            /**
             * Created At
             * @default
             */
            created_at?: string;
            /** Evidence */
            evidence: components["schemas"]["GraphEvidence"][];
            /** Flows */
            flows: components["schemas"]["SystemFlow"][];
            /** Groups */
            groups: components["schemas"]["SystemGroup"][];
            /** Introduction */
            introduction: string;
            /** Limitations */
            limitations?: string[];
            /** Model */
            model?: string | null;
            /**
             * Origin
             * @default static
             * @enum {string}
             */
            origin?: "static" | "gemini" | "nvidia";
            /**
             * Profile
             * @default system-architecture/1
             */
            profile?: string;
            /**
             * Readiness
             * @default analysis
             * @enum {string}
             */
            readiness?: "inventory" | "analysis";
            /** Relationships */
            relationships: components["schemas"]["SystemRelationship"][];
            /** Repository Url */
            repository_url: string;
            /**
             * Revision
             * @default
             */
            revision?: string;
            /**
             * Schema Version
             * @default 1.0.0
             * @enum {string}
             */
            schema_version?: "1.0.0" | "2.0.0";
            /**
             * Scope
             * @default
             */
            scope?: string;
            /** Source Paths */
            source_paths?: string[];
            /** Subsystems */
            subsystems?: components["schemas"]["SystemSubsystem"][];
            /** Title */
            title: string;
            /** Views */
            views: components["schemas"]["SystemView"][];
        };
        /** SystemExcerpt */
        SystemExcerpt: {
            /** Content */
            content: string;
            evidence: components["schemas"]["GraphEvidence"];
        };
        /** SystemFlow */
        SystemFlow: {
            /** Description */
            description: string;
            /** Id */
            id: string;
            /** Label */
            label: string;
            /** Relationship Ids */
            relationship_ids: string[];
        };
        /** SystemGenerate */
        SystemGenerate: {
            /**
             * Allow Excerpt Egress
             * @default false
             */
            allow_excerpt_egress?: boolean;
            /**
             * Allow Metadata Egress
             * @default false
             */
            allow_metadata_egress?: boolean;
            /** Commit */
            commit: string;
            /** Context Hash */
            context_hash: string;
            /** Idempotency Key */
            idempotency_key: string;
            /**
             * Preview Id
             * @default
             */
            preview_id?: string;
            /**
             * Scope
             * @default
             */
            scope?: string;
        };
        /** SystemGroup */
        SystemGroup: {
            /**
             * Category
             * @enum {string}
             */
            category: "frontend" | "backend" | "database" | "security" | "external" | "infrastructure" | "worker" | "messaging" | "library" | "tooling" | "mobile" | "cli" | "pipeline" | "documentation" | "other";
            /** Component Ids */
            component_ids: string[];
            /** Id */
            id: string;
            /** Label */
            label: string;
        };
        /** SystemInventory */
        SystemInventory: {
            /** Commit */
            commit: string;
            /** Complete */
            complete: boolean;
            /** Entries */
            entries: {
                [key: string]: unknown;
            }[];
            /** Next Cursor */
            next_cursor?: string | null;
            /** Scope */
            scope: string;
        };
        /** SystemJob */
        SystemJob: {
            /** Commit */
            commit: string;
            /** Created At */
            created_at: string;
            /** Error Code */
            error_code?: string | null;
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /** Phase */
            phase: string;
            /** Processed */
            processed: number;
            /**
             * Profile
             * @default system-architecture/1
             */
            profile?: string;
            /** Progress */
            progress?: {
                [key: string]: unknown;
            };
            /**
             * Project Id
             * Format: uuid
             */
            project_id: string;
            /**
             * Status
             * @enum {string}
             */
            status: "queued" | "running" | "completed" | "partial" | "interrupted" | "failed";
            /** Total */
            total: number;
        };
        /** SystemJobInput */
        SystemJobInput: {
            /** Commit */
            commit?: string | null;
            /** Idempotency Key */
            idempotency_key: string;
            /**
             * Operation
             * @default overview
             * @enum {string}
             */
            operation?: "overview" | "subsystem";
            /**
             * Scope
             * @default
             */
            scope?: string;
        };
        /** SystemPreviewRequest */
        SystemPreviewRequest: {
            /** Commit */
            commit: string;
            /**
             * Scope
             * @default
             */
            scope?: string;
        };
        /** SystemRelationship */
        SystemRelationship: {
            /**
             * Assessment
             * @default observed
             * @enum {string}
             */
            assessment?: "observed" | "documented" | "inferred";
            /**
             * Condition
             * @default
             */
            condition?: string;
            /** Evidence Ids */
            evidence_ids: string[];
            /** Id */
            id: string;
            /** Interactions */
            interactions?: components["schemas"]["ServiceInteraction"][];
            /**
             * Kind
             * @enum {string}
             */
            kind: "request" | "storage" | "integration" | "authorization" | "deployment" | "configuration" | "message";
            /** Label */
            label: string;
            /**
             * Protocol
             * @default
             */
            protocol?: string;
            /** Source */
            source: string;
            /** Target */
            target: string;
        };
        /** SystemRender */
        SystemRender: {
            /** Components */
            components: number;
            /** Html */
            html: string;
            /** Nonce */
            nonce: string;
            /** Truncated */
            truncated: boolean;
        };
        /** SystemSubsystem */
        SystemSubsystem: {
            /** Component Ids */
            component_ids?: string[];
            /** Ecosystem */
            ecosystem: string;
            /** Evidence Ids */
            evidence_ids?: string[];
            /** Id */
            id: string;
            /** Label */
            label: string;
            /** Path */
            path: string;
            /** Project Types */
            project_types?: string[];
        };
        /** SystemView */
        SystemView: {
            /** Component Ids */
            component_ids: string[];
            /** Description */
            description: string;
            /** Id */
            id: string;
            /** Label */
            label: string;
            /** Relationship Ids */
            relationship_ids: string[];
        };
        /** TestDecision */
        TestDecision: {
            /** Evidence Ids */
            evidence_ids?: string[];
            /** Reason */
            reason: string;
            /**
             * Schema Version
             * @default 1.0.0
             * @constant
             */
            schema_version?: "1.0.0";
            /** Test Id */
            test_id: string;
        };
        /** TestObservation */
        TestObservation: {
            /**
             * Duration Seconds
             * @default null
             */
            duration_seconds?: number | null;
            /**
             * Outcome
             * @enum {string}
             */
            outcome: "passed" | "failed" | "skipped" | "error";
            /** Test Id */
            test_id: string;
        };
        /** TestProposal */
        TestProposal: {
            /** Suggestions */
            suggestions: components["schemas"]["TestSuggestion"][];
        };
        /** TestSelection */
        TestSelection: {
            /**
             * Fallback Reason
             * @default null
             */
            fallback_reason?: string | null;
            /** Framework */
            framework: string;
            /**
             * Schema Version
             * @default 1.0.0
             * @constant
             */
            schema_version?: "1.0.0";
            /** Selected */
            selected: components["schemas"]["TestDecision"][];
            /** Skipped */
            skipped: components["schemas"]["TestDecision"][];
        };
        /** TestSuggestion */
        TestSuggestion: {
            /** Evidence Ids */
            evidence_ids: string[];
            /** Reason */
            reason: string;
            /** Test Id */
            test_id: string;
        };
        /** ThreadCreate */
        ThreadCreate: {
            /** Commit */
            commit: string;
            /** Idempotency Key */
            idempotency_key: string;
            /**
             * Title
             * @default Hỏi về repository
             */
            title?: string;
        };
        /** TokenInput */
        TokenInput: {
            /**
             * Token
             * Format: password
             */
            token: string;
        };
        /** UnaffectedServiceItem */
        UnaffectedServiceItem: {
            /** Category */
            category: string;
            /** Id */
            id: string;
            /** Label */
            label: string;
            /** Owner Names */
            owner_names?: string[];
            /**
             * Technology
             * @default
             */
            technology?: string;
        };
        /** UnreadCountView */
        UnreadCountView: {
            /**
             * Focus Unread
             * @default 0
             */
            focus_unread?: number;
            /** Pending Invites */
            pending_invites: number;
            /**
             * Schema Version
             * @default 1.0.0
             * @constant
             */
            schema_version?: "1.0.0";
            /** Total Badge */
            total_badge: number;
            /** Unread Notifications */
            unread_notifications: number;
        };
        /** UnresolvedClue */
        UnresolvedClue: {
            /** Changed Path */
            changed_path: string;
            /** Line */
            line?: number | null;
            /** Reason */
            reason: string;
            /** Reference */
            reference: string;
            /** Referencing Path */
            referencing_path: string;
        };
        /** UnresolvedRelation */
        UnresolvedRelation: {
            /**
             * Line
             * @default 1
             */
            line?: number;
            /** Path */
            path: string;
            /** Reason */
            reason: string;
            /** Reference */
            reference: string;
        };
        /** UsagePage */
        UsagePage: {
            /** Items */
            items: components["schemas"]["UsageRecord"][];
            /** Next Cursor */
            next_cursor?: string | null;
        };
        /** UsageRecord */
        UsageRecord: {
            /** Action */
            action: string;
            /** Actual Micro Usd */
            actual_micro_usd: number | null;
            /**
             * Created At
             * Format: date-time
             */
            created_at: string;
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /**
             * Project Id
             * Format: uuid
             */
            project_id: string;
            /** Reservation Micro Usd */
            reservation_micro_usd: number;
            /** Run Id */
            run_id: string | null;
            /** Status */
            status: string;
        };
        /** ValidationError */
        ValidationError: {
            /** Context */
            ctx?: Record<string, never>;
            /** Input */
            input?: unknown;
            /** Location */
            loc: (string | number)[];
            /** Message */
            msg: string;
            /** Error Type */
            type: string;
        };
        /** VersionCompareInput */
        VersionCompareInput: {
            /** Base */
            base: string;
            /** Target */
            target: string;
        };
        /** ViewState */
        ViewState: {
            /** Commit */
            commit: string;
            /** Expanded Paths */
            expanded_paths?: string[];
            /**
             * Focus Only
             * @default false
             */
            focus_only?: boolean;
            /** Path */
            path?: string | null;
            /** Stale */
            stale?: boolean | null;
            /**
             * Tab
             * @default graph
             * @enum {string}
             */
            tab?: "tree" | "graph" | "details";
            /**
             * Updated At
             * Format: date-time
             */
            updated_at: string;
            /** Version */
            version: number;
        };
        /** ViewStateInput */
        ViewStateInput: {
            /** Commit */
            commit: string;
            /** Expanded Paths */
            expanded_paths?: string[];
            /**
             * Focus Only
             * @default false
             */
            focus_only?: boolean;
            /** Path */
            path?: string | null;
            /**
             * Tab
             * @default graph
             * @enum {string}
             */
            tab?: "tree" | "graph" | "details";
            /** Version */
            version: number;
        };
        /** WatchInput */
        WatchInput: {
            /**
             * Automatic
             * @default false
             */
            automatic?: boolean;
            /** Branch */
            branch: string;
            /**
             * Interval Seconds
             * @default 600
             */
            interval_seconds?: number;
            /** Paths */
            paths?: string[];
            /**
             * Version
             * @default 0
             */
            version?: number;
        };
        /** WatchScopeOption */
        WatchScopeOption: {
            /**
             * Depth
             * @default 1
             */
            depth?: number;
            /**
             * File Count
             * @default 0
             */
            file_count?: number;
            /** Group */
            group: string;
            /** Label */
            label: string;
            /** Path */
            path: string;
        };
        /** WatchScopeOptionsView */
        WatchScopeOptionsView: {
            /**
             * Architecture Ready
             * @default false
             */
            architecture_ready?: boolean;
            /** Commit */
            commit?: string | null;
            /** Options */
            options?: components["schemas"]["WatchScopeOption"][];
            /**
             * Schema Version
             * @default 1.0.0
             * @constant
             */
            schema_version?: "1.0.0";
            /** Services */
            services?: components["schemas"]["WatchServiceOption"][];
        };
        /** WatchServiceOption */
        WatchServiceOption: {
            /** Category */
            category: string;
            /** Id */
            id: string;
            /** Label */
            label: string;
            /**
             * Path Kind
             * @default directory
             * @enum {string}
             */
            path_kind?: "directory" | "service";
            /**
             * Technology
             * @default
             */
            technology?: string;
            /** Watch Path */
            watch_path: string;
        };
        /** WebCapabilities */
        WebCapabilities: {
            /** Local Demo */
            local_demo: boolean;
            /**
             * Schema Version
             * @default 1.0.0
             * @constant
             */
            schema_version?: "1.0.0";
        };
        /** WebRun */
        WebRun: {
            /**
             * Ai Status
             * @enum {string}
             */
            ai_status: "not_run" | "running" | "completed" | "failed";
            /** Base */
            base: string;
            /** Config Digest */
            config_digest: string;
            /** Error Code */
            error_code: string | null;
            /** Finished At */
            finished_at: string | null;
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /**
             * Project Id
             * Format: uuid
             */
            project_id: string;
            /** Report Available */
            report_available: boolean;
            /** Repository Url */
            repository_url: string;
            /**
             * Schema Version
             * @default 1.0.0
             * @constant
             */
            schema_version?: "1.0.0";
            /**
             * Started At
             * Format: date-time
             */
            started_at: string;
            /**
             * Status
             * @enum {string}
             */
            status: "queued" | "running" | "completed" | "failed" | "interrupted";
            /** Target */
            target: string;
        };
        /** WebhookReceipt */
        WebhookReceipt: {
            /** Accepted */
            accepted: boolean;
            /** Duplicate */
            duplicate: boolean;
            /** Scheduled */
            scheduled: number;
        };
        /**
         * WorkflowReport
         * @description v3 envelope preserves the complete v2 analysis without fake later stages.
         */
        WorkflowReport: {
            analysis: components["schemas"]["StageAnalysisReport"];
            execution: components["schemas"]["StageResult_ExecutionPayload_"];
            proposal: components["schemas"]["ProviderResult"];
            /**
             * Schema Version
             * @constant
             */
            schema_version: "3.0.0";
            selection: components["schemas"]["StageResult_SelectionManifest_"];
        };
    };
    responses: never;
    parameters: never;
    requestBodies: never;
    headers: never;
    pathItems: never;
}
export type $defs = Record<string, never>;
export interface operations {
    change_api_v1_auth_change_password_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["PasswordChange"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AuthMessage"];
                };
            };
            /** @description Bad Request */
            400: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AuthErrorResponse"];
                };
            };
            /** @description Unauthorized */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AuthErrorResponse"];
                };
            };
            /** @description Forbidden */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AuthErrorResponse"];
                };
            };
            /** @description Unprocessable Content */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AuthErrorResponse"];
                };
            };
            /** @description Too Many Requests */
            429: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AuthErrorResponse"];
                };
            };
            /** @description Service Unavailable */
            503: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AuthErrorResponse"];
                };
            };
        };
    };
    get_csrf_api_v1_auth_csrf_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["CsrfToken"];
                };
            };
            /** @description Bad Request */
            400: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AuthErrorResponse"];
                };
            };
            /** @description Unauthorized */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AuthErrorResponse"];
                };
            };
            /** @description Forbidden */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AuthErrorResponse"];
                };
            };
            /** @description Unprocessable Content */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AuthErrorResponse"];
                };
            };
            /** @description Too Many Requests */
            429: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AuthErrorResponse"];
                };
            };
            /** @description Service Unavailable */
            503: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AuthErrorResponse"];
                };
            };
        };
    };
    forgot_api_v1_auth_forgot_password_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["EmailInput"];
            };
        };
        responses: {
            /** @description Successful Response */
            202: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AuthMessage"];
                };
            };
            /** @description Bad Request */
            400: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AuthErrorResponse"];
                };
            };
            /** @description Unauthorized */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AuthErrorResponse"];
                };
            };
            /** @description Forbidden */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AuthErrorResponse"];
                };
            };
            /** @description Unprocessable Content */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AuthErrorResponse"];
                };
            };
            /** @description Too Many Requests */
            429: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AuthErrorResponse"];
                };
            };
            /** @description Service Unavailable */
            503: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AuthErrorResponse"];
                };
            };
        };
    };
    unlink_github_api_v1_auth_github_delete: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["CurrentUser"];
                };
            };
            /** @description Bad Request */
            400: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AuthErrorResponse"];
                };
            };
            /** @description Unauthorized */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AuthErrorResponse"];
                };
            };
            /** @description Forbidden */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AuthErrorResponse"];
                };
            };
            /** @description Unprocessable Content */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AuthErrorResponse"];
                };
            };
            /** @description Too Many Requests */
            429: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AuthErrorResponse"];
                };
            };
            /** @description Service Unavailable */
            503: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AuthErrorResponse"];
                };
            };
        };
    };
    finish_github_oauth_api_v1_auth_github_oauth_callback_get: {
        parameters: {
            query?: {
                code?: string;
                state?: string;
                error?: string;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": unknown;
                };
            };
            /** @description Bad Request */
            400: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AuthErrorResponse"];
                };
            };
            /** @description Unauthorized */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AuthErrorResponse"];
                };
            };
            /** @description Forbidden */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AuthErrorResponse"];
                };
            };
            /** @description Unprocessable Content */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AuthErrorResponse"];
                };
            };
            /** @description Too Many Requests */
            429: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AuthErrorResponse"];
                };
            };
            /** @description Service Unavailable */
            503: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AuthErrorResponse"];
                };
            };
        };
    };
    start_github_oauth_api_v1_auth_github_oauth_start_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["GithubOAuthStart"];
                };
            };
            /** @description Bad Request */
            400: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AuthErrorResponse"];
                };
            };
            /** @description Unauthorized */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AuthErrorResponse"];
                };
            };
            /** @description Forbidden */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AuthErrorResponse"];
                };
            };
            /** @description Unprocessable Content */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AuthErrorResponse"];
                };
            };
            /** @description Too Many Requests */
            429: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AuthErrorResponse"];
                };
            };
            /** @description Service Unavailable */
            503: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AuthErrorResponse"];
                };
            };
        };
    };
    finish_google_oauth_api_v1_auth_google_oauth_callback_get: {
        parameters: {
            query?: {
                code?: string;
                state?: string;
                error?: string;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": unknown;
                };
            };
            /** @description Bad Request */
            400: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AuthErrorResponse"];
                };
            };
            /** @description Unauthorized */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AuthErrorResponse"];
                };
            };
            /** @description Forbidden */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AuthErrorResponse"];
                };
            };
            /** @description Unprocessable Content */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AuthErrorResponse"];
                };
            };
            /** @description Too Many Requests */
            429: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AuthErrorResponse"];
                };
            };
            /** @description Service Unavailable */
            503: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AuthErrorResponse"];
                };
            };
        };
    };
    login_api_v1_auth_login_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["Login"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["CurrentUser"];
                };
            };
            /** @description Bad Request */
            400: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AuthErrorResponse"];
                };
            };
            /** @description Unauthorized */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AuthErrorResponse"];
                };
            };
            /** @description Forbidden */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AuthErrorResponse"];
                };
            };
            /** @description Unprocessable Content */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AuthErrorResponse"];
                };
            };
            /** @description Too Many Requests */
            429: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AuthErrorResponse"];
                };
            };
            /** @description Service Unavailable */
            503: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AuthErrorResponse"];
                };
            };
        };
    };
    logout_api_v1_auth_logout_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AuthMessage"];
                };
            };
            /** @description Bad Request */
            400: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AuthErrorResponse"];
                };
            };
            /** @description Unauthorized */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AuthErrorResponse"];
                };
            };
            /** @description Forbidden */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AuthErrorResponse"];
                };
            };
            /** @description Unprocessable Content */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AuthErrorResponse"];
                };
            };
            /** @description Too Many Requests */
            429: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AuthErrorResponse"];
                };
            };
            /** @description Service Unavailable */
            503: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AuthErrorResponse"];
                };
            };
        };
    };
    me_api_v1_auth_me_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["CurrentUser"];
                };
            };
            /** @description Bad Request */
            400: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AuthErrorResponse"];
                };
            };
            /** @description Unauthorized */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AuthErrorResponse"];
                };
            };
            /** @description Forbidden */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AuthErrorResponse"];
                };
            };
            /** @description Unprocessable Content */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AuthErrorResponse"];
                };
            };
            /** @description Too Many Requests */
            429: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AuthErrorResponse"];
                };
            };
            /** @description Service Unavailable */
            503: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AuthErrorResponse"];
                };
            };
        };
    };
    update_me_api_v1_auth_me_patch: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["ProfileUpdate"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["CurrentUser"];
                };
            };
            /** @description Bad Request */
            400: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AuthErrorResponse"];
                };
            };
            /** @description Unauthorized */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AuthErrorResponse"];
                };
            };
            /** @description Forbidden */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AuthErrorResponse"];
                };
            };
            /** @description Unprocessable Content */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AuthErrorResponse"];
                };
            };
            /** @description Too Many Requests */
            429: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AuthErrorResponse"];
                };
            };
            /** @description Service Unavailable */
            503: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AuthErrorResponse"];
                };
            };
        };
    };
    start_github_login_api_v1_auth_oauth_github_login_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["GithubOAuthStart"];
                };
            };
            /** @description Bad Request */
            400: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AuthErrorResponse"];
                };
            };
            /** @description Unauthorized */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AuthErrorResponse"];
                };
            };
            /** @description Forbidden */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AuthErrorResponse"];
                };
            };
            /** @description Unprocessable Content */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AuthErrorResponse"];
                };
            };
            /** @description Too Many Requests */
            429: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AuthErrorResponse"];
                };
            };
            /** @description Service Unavailable */
            503: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AuthErrorResponse"];
                };
            };
        };
    };
    start_google_login_api_v1_auth_oauth_google_login_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["GithubOAuthStart"];
                };
            };
            /** @description Bad Request */
            400: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AuthErrorResponse"];
                };
            };
            /** @description Unauthorized */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AuthErrorResponse"];
                };
            };
            /** @description Forbidden */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AuthErrorResponse"];
                };
            };
            /** @description Unprocessable Content */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AuthErrorResponse"];
                };
            };
            /** @description Too Many Requests */
            429: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AuthErrorResponse"];
                };
            };
            /** @description Service Unavailable */
            503: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AuthErrorResponse"];
                };
            };
        };
    };
    register_api_v1_auth_register_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["Registration"];
            };
        };
        responses: {
            /** @description Successful Response */
            202: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AuthMessage"];
                };
            };
            /** @description Bad Request */
            400: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AuthErrorResponse"];
                };
            };
            /** @description Unauthorized */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AuthErrorResponse"];
                };
            };
            /** @description Forbidden */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AuthErrorResponse"];
                };
            };
            /** @description Unprocessable Content */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AuthErrorResponse"];
                };
            };
            /** @description Too Many Requests */
            429: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AuthErrorResponse"];
                };
            };
            /** @description Service Unavailable */
            503: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AuthErrorResponse"];
                };
            };
        };
    };
    resend_api_v1_auth_resend_verification_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["EmailInput"];
            };
        };
        responses: {
            /** @description Successful Response */
            202: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AuthMessage"];
                };
            };
            /** @description Bad Request */
            400: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AuthErrorResponse"];
                };
            };
            /** @description Unauthorized */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AuthErrorResponse"];
                };
            };
            /** @description Forbidden */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AuthErrorResponse"];
                };
            };
            /** @description Unprocessable Content */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AuthErrorResponse"];
                };
            };
            /** @description Too Many Requests */
            429: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AuthErrorResponse"];
                };
            };
            /** @description Service Unavailable */
            503: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AuthErrorResponse"];
                };
            };
        };
    };
    reset_api_v1_auth_reset_password_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["PasswordReset"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AuthMessage"];
                };
            };
            /** @description Bad Request */
            400: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AuthErrorResponse"];
                };
            };
            /** @description Unauthorized */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AuthErrorResponse"];
                };
            };
            /** @description Forbidden */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AuthErrorResponse"];
                };
            };
            /** @description Unprocessable Content */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AuthErrorResponse"];
                };
            };
            /** @description Too Many Requests */
            429: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AuthErrorResponse"];
                };
            };
            /** @description Service Unavailable */
            503: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AuthErrorResponse"];
                };
            };
        };
    };
    verify_api_v1_auth_verify_email_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["TokenInput"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AuthMessage"];
                };
            };
            /** @description Bad Request */
            400: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AuthErrorResponse"];
                };
            };
            /** @description Unauthorized */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AuthErrorResponse"];
                };
            };
            /** @description Forbidden */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AuthErrorResponse"];
                };
            };
            /** @description Unprocessable Content */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AuthErrorResponse"];
                };
            };
            /** @description Too Many Requests */
            429: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AuthErrorResponse"];
                };
            };
            /** @description Service Unavailable */
            503: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AuthErrorResponse"];
                };
            };
        };
    };
    capabilities_api_v1_capabilities_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["WebCapabilities"];
                };
            };
        };
    };
    guide_api_v1_chatbot_guide_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ChatbotGuide"];
                };
            };
        };
    };
    webhook_api_v1_github_webhook_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["WebhookReceipt"];
                };
            };
        };
    };
    accept_invite_api_v1_invites_accept_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["InviteAcceptInput"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["InviteAcceptResult"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    pending_invites_api_v1_invites_pending_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["PendingInviteView"][];
                };
            };
        };
    };
    list_notifications_api_v1_notifications_get: {
        parameters: {
            query?: {
                project_id?: string | null;
                unread_only?: boolean;
                focus_only?: boolean;
                cursor?: string | null;
                limit?: number;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["CommitNotificationPage"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    mark_all_read_api_v1_notifications_read_all_post: {
        parameters: {
            query?: {
                project_id?: string | null;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    unread_count_api_v1_notifications_unread_count_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["UnreadCountView"];
                };
            };
        };
    };
    mark_read_api_v1_notifications__notification_id__read_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                notification_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    listing_api_v1_projects_get: {
        parameters: {
            query?: {
                search?: string;
                archived?: boolean;
                deleted?: boolean;
                cursor?: string | null;
                limit?: number;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProjectPage"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    create_api_v1_projects_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["ProjectCreate"];
            };
        };
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Project"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    detail_api_v1_projects__project_id__get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                project_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Project"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    delete_api_v1_projects__project_id__delete: {
        parameters: {
            query?: {
                permanent?: boolean;
            };
            header?: never;
            path: {
                project_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["ProjectVersion"];
            };
        };
        responses: {
            /** @description Successful Response */
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    update_api_v1_projects__project_id__patch: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                project_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["ProjectUpdate"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Project"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    activity_api_v1_projects__project_id__activity_get: {
        parameters: {
            query?: {
                cursor?: string | null;
                limit?: number;
            };
            header?: never;
            path: {
                project_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ActivityPage"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    listing_api_v1_projects__project_id__analysis_jobs_get: {
        parameters: {
            query?: {
                cursor?: string | null;
                limit?: number;
            };
            header?: never;
            path: {
                project_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["RepositoryJobPage"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    create_api_v1_projects__project_id__analysis_jobs_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                project_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["RepositoryJobInput"];
            };
        };
        responses: {
            /** @description Successful Response */
            202: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["RepositoryJob"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    get_api_v1_projects__project_id__analysis_jobs__identity__get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                project_id: string;
                identity: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["RepositoryJob"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    impact_result_api_v1_projects__project_id__analysis_jobs__identity__impact_get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                project_id: string;
                identity: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["CommitImpact"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    resume_api_v1_projects__project_id__analysis_jobs__identity__resume_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                project_id: string;
                identity: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            202: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["RepositoryJob"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    architecture_api_v1_projects__project_id__architecture_get: {
        parameters: {
            query?: {
                commit?: string | null;
            };
            header?: never;
            path: {
                project_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ArchitectureView"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    preview_api_v1_projects__project_id__architecture_context_preview_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                project_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["SnapshotRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ArchitecturePreview"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    generate_api_v1_projects__project_id__architecture_generations_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                project_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["ArchitectureGenerate"];
            };
        };
        responses: {
            /** @description Successful Response */
            202: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AiJob"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    generation_api_v1_projects__project_id__architecture_generations__identity__get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                project_id: string;
                identity: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AiJob"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    source_api_v1_projects__project_id__architecture_source_get: {
        parameters: {
            query: {
                commit: string;
                path: string;
                start?: number;
                end?: number;
            };
            header?: never;
            path: {
                project_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["SourceRange"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    get_api_v1_projects__project_id__architecture_system_get: {
        parameters: {
            query?: {
                commit?: string | null;
                scope?: string;
                revision?: string | null;
            };
            header?: never;
            path: {
                project_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["SystemArchitectureView"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    context_api_v1_projects__project_id__architecture_system_context_preview_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                project_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["SystemPreviewRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["SystemContext"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    generate_api_v1_projects__project_id__architecture_system_generations_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                project_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["SystemGenerate"];
            };
        };
        responses: {
            /** @description Successful Response */
            202: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["SystemJob"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    inventory_api_v1_projects__project_id__architecture_system_inventory_get: {
        parameters: {
            query: {
                commit: string;
                scope?: string;
                cursor?: number;
                limit?: number;
            };
            header?: never;
            path: {
                project_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["SystemInventory"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    prepare_api_v1_projects__project_id__architecture_system_jobs_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                project_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["SystemJobInput"];
            };
        };
        responses: {
            /** @description Successful Response */
            202: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["SystemJob"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    job_api_v1_projects__project_id__architecture_system_jobs__identity__get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                project_id: string;
                identity: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["SystemJob"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    resume_api_v1_projects__project_id__architecture_system_jobs__identity__resume_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                project_id: string;
                identity: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            202: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["SystemJob"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    render_api_v1_projects__project_id__architecture_system_render_get: {
        parameters: {
            query: {
                commit: string;
                view?: string;
                group?: string | null;
                scope?: string;
                revision?: string | null;
            };
            header?: never;
            path: {
                project_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["SystemRender"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    source_api_v1_projects__project_id__architecture_system_source_get: {
        parameters: {
            query: {
                commit: string;
                path: string;
                start?: number;
                end?: number;
            };
            header?: never;
            path: {
                project_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["SourceRange"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    archive_api_v1_projects__project_id__archive_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                project_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["ProjectVersion"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Project"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    assistance_list_api_v1_projects__project_id__assistance_ai_get: {
        parameters: {
            query: {
                commit: string;
            };
            header?: never;
            path: {
                project_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AiJob"][];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    assistance_api_v1_projects__project_id__assistance_ai_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                project_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["AssistanceAiRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            202: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AiJob"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    assistance_get_api_v1_projects__project_id__assistance_ai__request_id__get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                project_id: string;
                request_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AiJob"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    check_api_v1_projects__project_id__assistant_check_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                project_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            202: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["RepositoryWatch"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    notifications_api_v1_projects__project_id__assistant_notifications_get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                project_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ChangeNotification"][];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    mark_read_api_v1_projects__project_id__assistant_notifications__notification_id__read_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                project_id: string;
                notification_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    overview_api_v1_projects__project_id__assistant_overview_post: {
        parameters: {
            query?: {
                commit?: string | null;
            };
            header?: never;
            path: {
                project_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AssistantReply"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    threads_api_v1_projects__project_id__assistant_threads_get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                project_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AssistantThread"][];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    create_thread_api_v1_projects__project_id__assistant_threads_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                project_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["ThreadCreate"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AssistantThread"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    delete_thread_api_v1_projects__project_id__assistant_threads__thread_id__delete: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                project_id: string;
                thread_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    messages_api_v1_projects__project_id__assistant_threads__thread_id__messages_get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                project_id: string;
                thread_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AssistantMessage"][];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    send_api_v1_projects__project_id__assistant_threads__thread_id__messages_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                project_id: string;
                thread_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["MessageCreate"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AssistantMessage"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    preview_api_v1_projects__project_id__assistant_threads__thread_id__preview_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                project_id: string;
                thread_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["MessageCreate"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AssistantReply"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    preview_api_v1_projects__project_id__assistant_v2_consent_preview_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                project_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["ChatThreadInput"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ChatConsentPreview"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    grant_api_v1_projects__project_id__assistant_v2_consents_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                project_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["ChatConsentInput"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ChatConsentPreview"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    revoke_api_v1_projects__project_id__assistant_v2_consents__consent_id__delete: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                project_id: string;
                consent_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    context_api_v1_projects__project_id__assistant_v2_context_get: {
        parameters: {
            query?: {
                commit?: string | null;
            };
            header?: never;
            path: {
                project_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ChatContext"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    prepare_api_v1_projects__project_id__assistant_v2_prepare_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                project_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["SystemJobInput"];
            };
        };
        responses: {
            /** @description Successful Response */
            202: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["SystemJob"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    threads_api_v1_projects__project_id__assistant_v2_threads_get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                project_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ChatThread"][];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    thread_api_v1_projects__project_id__assistant_v2_threads_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                project_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["ChatThreadInput"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ChatThread"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    messages_api_v1_projects__project_id__assistant_v2_threads__thread_id__messages_get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                project_id: string;
                thread_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ChatMessage"][];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    send_api_v1_projects__project_id__assistant_v2_threads__thread_id__messages_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                project_id: string;
                thread_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["ChatSend"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ChatMessage"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    watch_api_v1_projects__project_id__assistant_watch_get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                project_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["RepositoryWatch"] | null;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    save_watch_api_v1_projects__project_id__assistant_watch_put: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                project_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["WatchInput"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["RepositoryWatch"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    cached_changes_api_v1_projects__project_id__changes_cached_get: {
        parameters: {
            query: {
                commit: string;
                base?: string | null;
            };
            header?: never;
            path: {
                project_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["CachedCommitImpactView"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    service_impact_overview_api_v1_projects__project_id__changes_service_overview_get: {
        parameters: {
            query: {
                commit: string;
                base?: string | null;
            };
            header?: never;
            path: {
                project_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["CommitServiceImpactOverview"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    generate_service_overview_ai_api_v1_projects__project_id__changes_service_overview_ai_summary_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                project_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["ServiceOverviewAiRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ServiceOverviewAiSummary"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    generate_service_deep_ai_api_v1_projects__project_id__changes_service_overview_service_ai_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                project_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["ServiceDeepAiRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ServiceDeepAiExplanation"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    set_commit_impact_ack_api_v1_projects__project_id__commits__commit__impact_ack_put: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                project_id: string;
                commit: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["ImpactAckUpdate"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ImpactAckView"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    commit_impact_team_status_api_v1_projects__project_id__commits__commit__impact_status_get: {
        parameters: {
            query?: {
                base?: string | null;
            };
            header?: never;
            path: {
                project_id: string;
                commit: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["CommitImpactTeamStatus"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    build_api_v1_projects__project_id__diagrams__commit__post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                project_id: string;
                commit: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["DiagramQuery"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["DiagramDocument"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    directory_api_v1_projects__project_id__diagrams__commit__directory_get: {
        parameters: {
            query?: {
                path?: string;
                search?: string;
                cursor?: number;
                limit?: number;
                hidden?: boolean;
            };
            header?: never;
            path: {
                project_id: string;
                commit: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["DirectoryPage"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    state_api_v1_projects__project_id__diagrams__commit__state__mode__get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                project_id: string;
                commit: string;
                mode: "structure" | "architecture" | "dependencies";
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["DiagramState"] | null;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    save_state_api_v1_projects__project_id__diagrams__commit__state__mode__put: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                project_id: string;
                commit: string;
                mode: "structure" | "architecture" | "dependencies";
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["DiagramStateInput"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["DiagramState"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    versions_api_v1_projects__project_id__graph_comparisons_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                project_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["VersionCompareInput"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["GraphDelta"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    list_impact_explanations_api_v1_projects__project_id__impact_explanations_get: {
        parameters: {
            query: {
                commit: string;
                base?: string | null;
            };
            header?: never;
            path: {
                project_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ImpactAiExplanationList"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    generate_impact_explanation_api_v1_projects__project_id__impact_explanations_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                project_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["ImpactAiGenerateRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ImpactAiExplanation"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    preview_impact_explanation_api_v1_projects__project_id__impact_explanations_preview_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                project_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["ImpactAiPreviewRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ImpactAiPreview"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    list_invites_api_v1_projects__project_id__invites_get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                project_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProjectInvite"][];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    create_invite_api_v1_projects__project_id__invites_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                project_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["ProjectInviteCreate"];
            };
        };
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProjectInviteCreated"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    revoke_invite_api_v1_projects__project_id__invites__invite_id__delete: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                project_id: string;
                invite_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    list_members_api_v1_projects__project_id__members_get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                project_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProjectMemberList"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    update_watch_paths_api_v1_projects__project_id__members_me_watch_paths_put: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                project_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["MemberWatchPathsUpdate"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["MemberWatchPathsUpdate"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    watch_scope_options_api_v1_projects__project_id__members_watch_options_get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                project_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["WatchScopeOptionsView"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    remove_member_api_v1_projects__project_id__members__member_id__delete: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                project_id: string;
                member_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    update_member_github_api_v1_projects__project_id__members__member_id__patch: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                project_id: string;
                member_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["ProjectMemberGithubUpdate"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProjectMemberList"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    update_member_watch_paths_api_v1_projects__project_id__members__member_id__watch_paths_put: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                project_id: string;
                member_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["MemberWatchPathsUpdate"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["MemberWatchPathsUpdate"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    listing_api_v1_projects__project_id__notes_get: {
        parameters: {
            query?: {
                cursor?: string | null;
                limit?: number;
                current?: string | null;
            };
            header?: never;
            path: {
                project_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["NotePage"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    create_api_v1_projects__project_id__notes_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                project_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["NoteCreate"];
            };
        };
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Note"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    update_api_v1_projects__project_id__notes__note_id__patch: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                project_id: string;
                note_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["NoteUpdate"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Note"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    sync_latest_api_v1_projects__project_id__notifications_sync_latest_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                project_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["CommitNotificationItem"] | null;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    ai_preview_api_v1_projects__project_id__notifications__notification_id__ai_preview_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                project_id: string;
                notification_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["CommitDigestAiPreview"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    ai_summary_api_v1_projects__project_id__notifications__notification_id__ai_summary_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                project_id: string;
                notification_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["CommitDigestAiGenerate"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["CommitDigestAiSummary"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    recover_api_v1_projects__project_id__recover_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                project_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["ProjectVersion"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Project"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    repository_api_v1_projects__project_id__repository_get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                project_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["RepositoryOverview"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    status_api_v1_projects__project_id__repository_sync_get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                project_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["RepositorySyncStatus"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    check_api_v1_projects__project_id__repository_sync_check_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                project_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["RepositorySyncStatus"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    commit_api_v1_projects__project_id__repository_commits__commit__get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                project_id: string;
                commit: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["RepositoryCommit"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    restore_api_v1_projects__project_id__restore_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                project_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["ProjectVersion"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Project"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    listing_api_v1_projects__project_id__runs_get: {
        parameters: {
            query?: {
                cursor?: string | null;
                limit?: number;
            };
            header?: never;
            path: {
                project_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["RunPage"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    create_api_v1_projects__project_id__runs_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                project_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["RunCreate"];
            };
        };
        responses: {
            /** @description Successful Response */
            202: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["WebRun"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    detail_api_v1_projects__project_id__runs__run_id__get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                project_id: string;
                run_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["WebRun"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    request_ai_api_v1_projects__project_id__runs__run_id__ai_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                project_id: string;
                run_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["AiRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            202: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AiJob"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    detail_api_v1_projects__project_id__runs__run_id__ai__request_id__get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                project_id: string;
                run_id: string;
                request_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AiJob"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    run_api_v1_projects__project_id__runs__run_id__export_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                project_id: string;
                run_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["DurableRunExport"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    report_api_v1_projects__project_id__runs__run_id__report_get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                project_id: string;
                run_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["SavedRunReport"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    compare_api_v1_projects__project_id__scenario_comparisons_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                project_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["ScenarioCompareInput"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ScenarioComparison"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    listing_api_v1_projects__project_id__scenarios_get: {
        parameters: {
            query?: {
                cursor?: string | null;
                limit?: number;
            };
            header?: never;
            path: {
                project_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ScenarioViewPage"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    create_api_v1_projects__project_id__scenarios_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                project_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["ScenarioCreate"];
            };
        };
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ScenarioView"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    detail_api_v1_projects__project_id__scenarios__scenario_id__get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                project_id: string;
                scenario_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ScenarioView"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    scenario_api_v1_projects__project_id__scenarios__scenario_id__export_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                project_id: string;
                scenario_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ScenarioExport"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    graph_api_v1_projects__project_id__scenarios__scenario_id__graph_get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                project_id: string;
                scenario_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["GraphView"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    source_api_v1_projects__project_id__scenarios__scenario_id__source_get: {
        parameters: {
            query?: {
                start?: number;
                end?: number;
            };
            header?: never;
            path: {
                project_id: string;
                scenario_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["SourceRange"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    materialize_api_v1_projects__project_id__snapshots_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                project_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["SnapshotRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["SnapshotInfo"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    calls_api_v1_projects__project_id__snapshots__commit__calls_get: {
        parameters: {
            query: {
                node: string;
                depth?: number;
                limit?: number;
            };
            header?: never;
            path: {
                project_id: string;
                commit: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["CallPaths"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    graph_api_v1_projects__project_id__snapshots__commit__graph_get: {
        parameters: {
            query?: {
                focus?: string | null;
                limit?: number;
                direction?: "both" | "dependencies" | "dependents";
                depth?: number;
            };
            header?: never;
            path: {
                project_id: string;
                commit: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["GraphView"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    hotspots_api_v1_projects__project_id__snapshots__commit__hotspots_get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                project_id: string;
                commit: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Hotspots"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    impact_api_v1_projects__project_id__snapshots__commit__impact_get: {
        parameters: {
            query: {
                path: string;
            };
            header?: never;
            path: {
                project_id: string;
                commit: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ImpactSummary"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    nodes_api_v1_projects__project_id__snapshots__commit__nodes_get: {
        parameters: {
            query?: {
                offset?: number;
                limit?: number;
                search?: string;
            };
            header?: never;
            path: {
                project_id: string;
                commit: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ExplorerNode"][];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    guide_api_v1_projects__project_id__snapshots__commit__reading_guide_get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                project_id: string;
                commit: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ReadingGuide"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    search_api_v1_projects__project_id__snapshots__commit__search_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                project_id: string;
                commit: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["FeatureQuery"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["FeatureSearch"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    source_api_v1_projects__project_id__snapshots__commit__source_get: {
        parameters: {
            query: {
                path: string;
                start?: number;
                end?: number;
            };
            header?: never;
            path: {
                project_id: string;
                commit: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["SourceRange"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    tree_api_v1_projects__project_id__snapshots__commit__tree_get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                project_id: string;
                commit: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["RepositoryTree"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    tree_api_v1_projects__project_id__tree_get: {
        parameters: {
            query: {
                commit: string;
            };
            header?: never;
            path: {
                project_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["RepositoryTree"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    view_api_v1_projects__project_id__view_state_get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                project_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ViewState"] | null;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    save_api_v1_projects__project_id__view_state_put: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                project_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["ViewStateInput"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ViewState"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    create_api_v1_reporting_views_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["DashboardQuery"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Dashboard"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    read_api_v1_reporting_views__view_id__get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                view_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Dashboard"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    download_api_v1_reporting_views__view_id__csv_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                view_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": unknown;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    listing_api_v1_reporting_views__view_id__runs_get: {
        parameters: {
            query?: {
                offset?: number;
                limit?: number;
            };
            header?: never;
            path: {
                view_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["RunPage"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    usage_api_v1_reporting_views__view_id__usage_get: {
        parameters: {
            query?: {
                offset?: number;
                limit?: number;
            };
            header?: never;
            path: {
                view_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["UsagePage"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    usage_api_v1_usage_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AiQuota"];
                };
            };
        };
    };
    health_health_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HealthResponse"];
                };
            };
        };
    };
    inspect_repository_repositories_inspect_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["RepositoryLookup"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["RepositoryOverview"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    repository_tree_repositories_tree_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["RepositoryTreeRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["RepositoryTree"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    analyze_repository_repository_analyses_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["RepositoryAnalysisRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["RepositoryAnalysisResponse"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
}
