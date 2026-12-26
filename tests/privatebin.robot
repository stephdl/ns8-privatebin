*** Settings ***
Library    SSHLibrary
Resource    api.resource

*** Variables ***
# install tests the image under test, update starts from the stephdl forge release
${SCENARIO}    install
${CLUSTER_USER}     admin
${CLUSTER_PASSWORD}    Nethesis,1234
# Any resolvable-looking name: the schema demands a dot, nothing resolves it.
${TEST_HOST}    privatebin.ns8-ci.test
${BASE_CONFIG}    "host":"${TEST_HOST}","lets_encrypt":false,"name":"CI \\"Paste\\" $HOME","notice":"Test banner","info":"","expire_default":"1day","expire_max":"1month","discussion":true,"open_discussion":false,"burn_after_reading_selected":false,"qrcode":true,"file_upload":true,"size_limit":20,"language_selection":true,"language_default":"auto","private_creators":false,"rate_limit":45,"ldap_domain":""
# Random bytes: PrivateBin refuses a low entropy ciphertext, it never decrypts it
${CIPHERTEXT}    Q2WeGrkRJu9IIss/xjqKWBo5RXcHxf2LS1yxUGvYkChAtiW5Q7En8eh+h5jGqC0MRa5cxilIpmKREz9VR1Oomc+cFE22vsG1oCNhze8+wWLBPLKVxrqIRCXaAe8c7AmpdpigESc3UJCQIgxa8FcCC7Tw4kAyclHS7RechkA/ThutETeoWauCfjTaRhXSwv7xv58yKupXD6zQfK46fXMYwW5dQ74Absoqwm/uFzAU94U6RzFIPyioSlC65sfD1OcPJrA4q6OejYR3Z/q+v7wUnBQALaoKRQWs9mI30mJ5o3sCNox9jpM9/MkmYNrcpedA
${USER_DOMAIN}    privatebin.ns8-ci.test
${COOKIES}    /tmp/privatebin.cookies
# 1x1 PNG
${LOGO}    iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg==

*** Keywords ***
Login to cluster-admin
    New Page    https://${NODE_ADDR}/cluster-admin/
    Fill Text    text="Username"    ${CLUSTER_USER}
    Click    button >> text="Continue"
    Fill Text    text="Password"    ${CLUSTER_PASSWORD}
    Click    button >> text="Log in"
    Wait For Elements State    css=#main-content    visible    timeout=10s

Get page
    [Arguments]    ${path}
    ${page} =    Execute Command
    ...    curl -sk --resolve ${TEST_HOST}:443:127.0.0.1 https://${TEST_HOST}${path}
    RETURN    ${page}

PrivateBin answers
    ${page} =    Get page    /
    Should Contain    ${page}    <title>CI "Paste" $HOME</title>

Post a document from
    [Arguments]    ${forwarded_for}
    # Straight to the app port: Traefik would replace X-Forwarded-For with the
    # test runner address. The body is not a valid document, PrivateBin answers
    # "Invalid data" once the address checks pass.
    ${port} =    Execute Command    runagent -m ${module_id} sh -c 'grep ^TCP_PORT= environment | cut -d= -f2'
    ${answer} =    Execute Command
    ...    curl -s -H 'X-Requested-With: JSONHttpRequest' -H 'X-Forwarded-For: ${forwarded_for}' --data '{"v":2,"ct":"x"}' http://127.0.0.1:${port}/
    RETURN    ${answer}

Curl status
    [Documentation]    Query PrivateBin through Traefik with the cookie jar,
    ...                return the status code and the redirect target.
    [Arguments]    ${path}    ${options}=${EMPTY}
    ${status} =    Execute Command
    ...    curl -sk -o /dev/null -w '\%{http_code} \%{redirect_url}' --resolve ${TEST_HOST}:443:127.0.0.1 -b ${COOKIES} -c ${COOKIES} ${options} https://${TEST_HOST}${path}
    RETURN    ${status}

Log in to PrivateBin
    [Arguments]    ${user}    ${password}
    ${status} =    Curl status    /_auth/api/login
    ...    -X POST -H 'Content-Type: application/json' --data '{"username":"${user}","password":"${password}"}'
    RETURN    ${status.strip()}

Editor asks for a login
    ${status} =    Curl status    /
    Should Be Equal    ${status}    302 https://${TEST_HOST}/_auth/login

Editor is open
    ${status} =    Curl status    /
    Should Be Equal    ${status.strip()}    200

Enable the stephdl forge
    ${repos} =    Execute Command    api-cli run cluster/list-repositories
    IF    '"name": "stephdl"' in $repos    RETURN
    ${rc} =    Execute Command
    ...    api-cli run add-repository --data '{"name":"stephdl","url":"https://forge.de-labrusse.fr/ns8/updates/","status":true}'
    ...    return_rc=True  return_stdout=False
    Should Be Equal As Integers    ${rc}  0

Read the stored document
    ${port} =    Execute Command    runagent -m ${module_id} sh -c 'grep ^TCP_PORT= environment | cut -d= -f2'
    ${answer} =    Execute Command
    ...    curl -s -H 'X-Requested-With: JSONHttpRequest' 'http://127.0.0.1:${port}/?${document_id}'
    # PrivateBin escapes the slashes in its JSON answer
    ${document} =    Evaluate    json.loads($answer)    modules=json
    Should Be Equal    ${document}[ct]    ${CIPHERTEXT}

Get health
    ${health} =    Run task    module/${module_id}/get-health    {}
    RETURN    ${health}

Random ciphertext
    # The ID is a hash of the ciphertext: each document and comment needs its own
    ${ct} =    Evaluate    base64.b64encode(os.urandom(192)).decode()    modules=base64,os
    RETURN    ${ct}

Send to PrivateBin
    [Arguments]    ${forwarded_for}    ${body}
    # One address per post, or the delay between documents refuses it
    ${port} =    Execute Command    runagent -m ${module_id} sh -c 'grep ^TCP_PORT= environment | cut -d= -f2'
    ${answer} =    Execute Command
    ...    curl -s -H 'X-Requested-With: JSONHttpRequest' -H 'X-Forwarded-For: ${forwarded_for}' --data '${body}' http://127.0.0.1:${port}/
    ${result} =    Evaluate    json.loads($answer)    modules=json
    Should Be Equal As Integers    ${result}[status]    0
    RETURN    ${result}[id]

Store a document
    [Arguments]    ${forwarded_for}    ${discussion}=0    ${burn}=0    ${extra}=${EMPTY}
    # PrivateBin takes extra values in the cipher parameters only
    ${ct} =    Random ciphertext
    ${id} =    Send to PrivateBin    ${forwarded_for}
    ...    {"v":2,"adata":[["AAAAAAAAAAAAAAAAAAAAAA==","AAAAAAAAAAA=",100000,256,128,"aes","gcm","zlib"${extra}],"plaintext",${discussion},${burn}],"ct":"${ct}","meta":{"expire":"1week"}}
    RETURN    ${id}    ${ct}

Store a comment
    [Arguments]    ${forwarded_for}    ${paste_id}
    ${ct} =    Random ciphertext
    Send to PrivateBin    ${forwarded_for}
    ...    {"v":2,"adata":["AAAAAAAAAAAAAAAAAAAAAA==","AAAAAAAAAAA=",100000,256,128,"aes","gcm","zlib"],"ct":"${ct}","pasteid":"${paste_id}","parentid":"${paste_id}"}

Fetch a document
    [Arguments]    ${id}
    ${port} =    Execute Command    runagent -m ${module_id} sh -c 'grep ^TCP_PORT= environment | cut -d= -f2'
    ${answer} =    Execute Command
    ...    curl -s -H 'X-Requested-With: JSONHttpRequest' 'http://127.0.0.1:${port}/?${id}'
    ${document} =    Evaluate    json.loads($answer)    modules=json
    RETURN    ${document}

Search documents
    [Arguments]    ${input}={}
    ${result} =    Run task    module/${module_id}/search-documents    ${input}
    RETURN    ${result}

Find one document
    [Arguments]    ${id}
    ${result} =    Search documents    {"id":"${id}"}
    Should Be Equal As Integers    ${result}[total]    1
    Length Should Be    ${result}[documents]    1
    Should Be Equal    ${result}[documents][0][id]    ${id}
    RETURN    ${result}[documents][0]

Listed IDs
    [Arguments]    ${result}
    ${ids} =    Evaluate    [document["id"] for document in $result["documents"]]
    RETURN    ${ids}

Remove a document
    [Arguments]    ${id}
    # api-cli prints "" for an action with no output: decoded, it is an empty text
    ${output} =    Run task    module/${module_id}/remove-document    {"id":"${id}"}
    Should Be Empty    ${output}

Removal is refused
    [Arguments]    ${id}    ${error}
    ${output} =    Run task    module/${module_id}/remove-document    {"id":"${id}"}
    ...    decode_json=${FALSE}    rc_expected=2
    Should Contain    ${output}    ${error}

Document path
    [Documentation]    Path of the document file inside the container, without its extension.
    [Arguments]    ${id}
    ${path} =    Set Variable    /srv/data/${id[0:2]}/${id[2:4]}/${id}
    RETURN    ${path}

In the container
    [Arguments]    ${command}
    ${rc} =    Execute Command    runagent -m ${module_id} podman exec privatebin-app ${command}
    ...    return_rc=True  return_stdout=False
    RETURN    ${rc}

Journal names the removal
    [Arguments]    ${journal}
    ${count} =    Execute Command    ${journal} | grep -c -F 'remove-document'
    Should Be True    ${count} > 0

*** Test Cases ***
Check if privatebin is installed correctly
    IF    '${SCENARIO}' == 'update'
        Enable the stephdl forge
        ${image} =    Set Variable    privatebin
    ELSE
        ${image} =    Set Variable    ${IMAGE_URL}
    END
    ${output}  ${rc} =    Execute Command    add-module ${image} 1
    ...    return_rc=True
    Should Be Equal As Integers    ${rc}  0
    &{output} =    Evaluate    ${output}
    Set Suite Variable    ${module_id}    ${output.module_id}

Check the fresh configuration
    ${config} =    Run task    module/${module_id}/get-configuration    {}
    Should Be Equal    ${config}[host]    ${EMPTY}
    Should Be Equal    ${config}[expire_default]    1week
    Should Not Be True    ${config}[file_upload]
    Should Not Be True    ${config}[logo_set]

Check the health of a new instance
    # The release the update scenario starts from has no get-health
    Skip If    '${SCENARIO}' == 'update'
    ${health} =    Get health
    Should Be Equal As Integers    ${health}[used_bytes]    0
    Should Be Equal    ${health}[cleanup][scheduled]    ${FALSE}
    Should Be Equal As Integers    ${health}[cleanup][last_run]    0
    Should Be Equal    ${health}[cleanup][failed]    ${FALSE}

Check a default expiration above the maximum is rejected
    ${output} =    Run task    module/${module_id}/configure-module
    ...    {${BASE_CONFIG.replace('"expire_default":"1day"', '"expire_default":"1year"')}}
    ...    decode_json=${FALSE}    rc_expected=2
    Should Contain    ${output}    expire_default_above_max

Check an SVG logo is rejected
    ${output} =    Run task    module/${module_id}/configure-module
    ...    {${BASE_CONFIG},"logo":"PHN2Zz48L3N2Zz4="}
    ...    decode_json=${FALSE}    rc_expected=2
    Should Contain    ${output}    logo_invalid_format

Check if privatebin can be configured
    Run task    module/${module_id}/configure-module    {${BASE_CONFIG},"logo":"${LOGO}"}

Check if privatebin configuration reads back
    ${config} =    Run task    module/${module_id}/get-configuration    {}
    Should Be Equal    ${config}[host]    ${TEST_HOST}
    Should Be Equal    ${config}[name]    CI "Paste" $HOME
    Should Be Equal As Integers    ${config}[size_limit]    20
    Should Be True    ${config}[logo_set]

Check if privatebin answers with the settings
    Wait Until Keyword Succeeds    20 times    3 seconds
    ...    PrivateBin answers
    ${page} =    Get page    /
    Should Contain    ${page}    Test banner
    Should Contain    ${page}    value="1month"
    Should Not Contain    ${page}    value="1year"

Check if the delay between documents is applied
    ${conf} =    Execute Command    runagent -m ${module_id} grep -E "^(limit|creators)" privatebin/conf.php
    Should Contain    ${conf}    limit = 45
    Should Not Contain    ${conf}    creators
    ${first} =    Post a document from    203.0.113.7
    Should Contain    ${first}    Invalid data
    ${second} =    Post a document from    203.0.113.7
    Should Contain    ${second}    Please wait 45 seconds
    # The delay counts per address
    ${other} =    Post a document from    203.0.113.8
    Should Contain    ${other}    Invalid data

Check if an old zero delay becomes 30 seconds
    Run task    module/${module_id}/configure-module    {${BASE_CONFIG.replace('"rate_limit":45', '"rate_limit":0')}}
    ${conf} =    Execute Command    runagent -m ${module_id} grep -E "^limit" privatebin/conf.php
    Should Contain    ${conf}    limit = 30
    ${config} =    Run task    module/${module_id}/get-configuration    {}
    Should Be Equal As Integers    ${config}[rate_limit]    30
    Run task    module/${module_id}/configure-module    {${BASE_CONFIG}}

Check if a document is stored
    # The previous configure-module restarted PrivateBin
    Wait Until Keyword Succeeds    20 times    3 seconds
    ...    PrivateBin answers
    # A well formed body from an address with no delay yet
    ${port} =    Execute Command    runagent -m ${module_id} sh -c 'grep ^TCP_PORT= environment | cut -d= -f2'
    ${body} =    Set Variable    {"v":2,"adata":[["AAAAAAAAAAAAAAAAAAAAAA==","AAAAAAAAAAA=",100000,256,128,"aes","gcm","zlib"],"plaintext",0,0],"ct":"${CIPHERTEXT}","meta":{"expire":"1week"}}
    ${answer} =    Execute Command
    ...    curl -s -H 'X-Requested-With: JSONHttpRequest' -H 'X-Forwarded-For: 203.0.113.50' --data '${body}' http://127.0.0.1:${port}/
    ${result} =    Evaluate    json.loads($answer)    modules=json
    Should Be Equal As Integers    ${result}[status]    0
    Set Global Variable    ${document_id}    ${result}[id]
    Read the stored document

Check if the size limits follow the setting
    ${nginx} =    Execute Command    runagent -m ${module_id} cat privatebin/nginx.conf
    Should Contain    ${nginx}    client_max_body_size 22M;
    ${php} =    Execute Command    runagent -m ${module_id} cat privatebin/php.ini
    Should Contain    ${php}    post_max_size=22M
    Should Contain    ${php}    upload_max_filesize=22M

Check if the custom logo is served
    ${svg} =    Get page    /img/icon.svg
    Should Contain    ${svg}    data:image/png;base64,${LOGO}

Check if the original logo comes back
    Run task    module/${module_id}/configure-module    {${BASE_CONFIG},"logo":""}
    ${config} =    Run task    module/${module_id}/get-configuration    {}
    Should Not Be True    ${config}[logo_set]
    Wait Until Keyword Succeeds    20 times    3 seconds
    ...    PrivateBin answers
    ${svg} =    Get page    /img/icon.svg
    Should Not Contain    ${svg}    data:image/png

Check if only private networks can create documents
    Run task    module/${module_id}/configure-module    {${BASE_CONFIG.replace('"private_creators":false', '"private_creators":true')}}
    Wait Until Keyword Succeeds    20 times    3 seconds
    ...    PrivateBin answers
    ${lan} =    Post a document from    192.168.1.5
    Should Contain    ${lan}    Invalid data
    # No delay for the creators networks
    ${again} =    Post a document from    192.168.1.5
    Should Contain    ${again}    Invalid data
    ${internet} =    Post a document from    8.8.8.8
    Should Contain    ${internet}    not authorized
    # Behind a trusted proxy the list is read from the right: the first public address is the visitor
    ${proxied_lan} =    Post a document from    192.168.1.5, 10.0.0.1
    Should Contain    ${proxied_lan}    Invalid data
    ${proxied_internet} =    Post a document from    192.168.1.5, 8.8.8.8, 10.0.0.1
    Should Contain    ${proxied_internet}    not authorized

Check if an update keeps the configuration and the documents
    # In the update scenario the module comes from the forge release, otherwise
    # it updates to the same image: both run the update-module.d hooks
    Run task    module/${module_id}/configure-module    {${BASE_CONFIG},"logo":"${LOGO}"}
    Run task    update-module    {"module_url":"${IMAGE_URL}","instances":["${module_id}"],"force":true}
    ${image} =    Execute Command    runagent -m ${module_id} sh -c 'grep ^IMAGE_URL= environment | cut -d= -f2'
    Should Be Equal    ${image}    ${IMAGE_URL}
    ${config} =    Run task    module/${module_id}/get-configuration    {}
    Should Be Equal    ${config}[name]    CI "Paste" $HOME
    Should Be Equal As Integers    ${config}[rate_limit]    45
    Should Be True    ${config}[logo_set]
    Wait Until Keyword Succeeds    20 times    3 seconds
    ...    PrivateBin answers
    ${svg} =    Get page    /img/icon.svg
    Should Contain    ${svg}    data:image/png;base64,${LOGO}
    Read the stored document

Check the health with a stored document
    ${health} =    Get health
    Should Be True    ${health}[used_bytes] > 0
    Should Be Equal    ${health}[cleanup][scheduled]    ${TRUE}
    Should Be Equal    ${health}[cleanup][failed]    ${FALSE}

Check the health while PrivateBin is stopped
    ${running} =    Get health
    ${rc} =    Execute Command    runagent -m ${module_id} systemctl --user stop privatebin.service
    ...    return_rc=True  return_stdout=False
    Should Be Equal As Integers    ${rc}  0
    ${stopped} =    Get health
    Should Be Equal As Integers    ${stopped}[used_bytes]    ${running}[used_bytes]
    ${rc} =    Execute Command    runagent -m ${module_id} systemctl --user start privatebin.service
    ...    return_rc=True  return_stdout=False
    Should Be Equal As Integers    ${rc}  0
    Wait Until Keyword Succeeds    20 times    3 seconds
    ...    PrivateBin answers
    [Teardown]    Execute Command    runagent -m ${module_id} systemctl --user start privatebin.service

Check the health while the timer is stopped
    ${rc} =    Execute Command    runagent -m ${module_id} systemctl --user stop privatebin-purge.timer
    ...    return_rc=True  return_stdout=False
    Should Be Equal As Integers    ${rc}  0
    ${health} =    Get health
    Should Be Equal    ${health}[cleanup][scheduled]    ${FALSE}
    ${rc} =    Execute Command    runagent -m ${module_id} systemctl --user start privatebin-purge.timer
    ...    return_rc=True  return_stdout=False
    Should Be Equal As Integers    ${rc}  0
    ${health} =    Get health
    Should Be Equal    ${health}[cleanup][scheduled]    ${TRUE}
    [Teardown]    Execute Command    runagent -m ${module_id} systemctl --user start privatebin-purge.timer

Check the list of documents
    ${result} =    Search documents
    Should Be True    ${result}[running]
    Should Be True    ${result}[total] >= 1
    ${ids} =    Listed IDs    ${result}
    Should Contain    ${ids}    ${document_id}
    ${row} =    Find one document    ${document_id}
    ${now} =    Execute Command    date +%s
    Should Be True    0 < ${row}[created] <= ${now}
    # Stored for one week
    Should Be True    ${row}[created] + 604000 < ${row}[expires] < ${row}[created] + 605600
    Should Be True    ${row}[bytes] > len($CIPHERTEXT)
    Should Be True    ${row}[readable]
    ${unknown} =    Search documents    {"id":"0123456789abcdef"}
    Should Be Equal As Integers    ${unknown}[total]    0
    Should Be Empty    ${unknown}[documents]

Check if a burn after reading document survives the list
    ${id}    ${ct} =    Store a document    203.0.113.60    burn=1
    ${result} =    Search documents
    ${ids} =    Listed IDs    ${result}
    Should Contain    ${ids}    ${id}
    Find one document    ${id}
    ${document} =    Fetch a document    ${id}
    Should Be Equal As Integers    ${document}[status]    0
    Should Be Equal    ${document}[ct]    ${ct}

Check if extra values do not change the expiration
    ${padding} =    Evaluate    "A" * 3000
    ${id}    ${ct} =    Store a document    203.0.113.61    extra=,"${padding}",{"expire_date":1}
    ${row} =    Find one document    ${id}
    Should Be True    ${row}[readable]
    Should Be True    ${row}[created] + 604000 < ${row}[expires] < ${row}[created] + 605600
    Remove a document    ${id}

Check if a damaged document is listed and removed
    ${id}    ${ct} =    Store a document    203.0.113.62
    ${path} =    Document path    ${id}
    # Written from the container, so the file keeps its owner
    ${rc} =    In the container    sh -c 'echo damaged > ${path}.php'
    Should Be Equal As Integers    ${rc}  0
    ${result} =    Search documents
    ${ids} =    Listed IDs    ${result}
    Should Contain    ${ids}    ${id}
    Should Contain    ${ids}    ${document_id}
    ${row} =    Find one document    ${id}
    Should Not Be True    ${row}[readable]
    Should Be Equal    ${row}[expires]    ${NONE}
    Remove a document    ${id}
    ${rc} =    In the container    test -e ${path}.php
    Should Be Equal As Integers    ${rc}  1
    # A damaged file left behind would upset the purge cases
    [Teardown]    Run Keyword If Test Failed    In the container    rm -f ${path}.php

Check if a removal takes the comments and keeps the others
    ${id}    ${ct} =    Store a document    203.0.113.63    discussion=1
    ${before} =    Find one document    ${id}
    Store a comment    203.0.113.64    ${id}
    ${after} =    Find one document    ${id}
    Should Be True    ${after}[bytes] > ${before}[bytes]
    ${path} =    Document path    ${id}
    ${rc} =    In the container    test -d ${path}.discussion
    Should Be Equal As Integers    ${rc}  0
    Remove a document    ${id}
    ${rc} =    In the container    test -e ${path}.php
    Should Be Equal As Integers    ${rc}  1
    ${rc} =    In the container    test -e ${path}.discussion
    Should Be Equal As Integers    ${rc}  1
    ${result} =    Search documents
    ${ids} =    Listed IDs    ${result}
    Should Not Contain    ${ids}    ${id}
    Should Contain    ${ids}    ${document_id}
    Read the stored document
    Removal is refused    ${id}    document_not_found

Check if a short ID is refused
    FOR    ${action}    IN    search-documents    remove-document
        Run task    module/${module_id}/${action}    {"id":"0123456789abcde"}
        ...    decode_json=${FALSE}    rc_expected=10
    END

Check the documents while PrivateBin is stopped
    ${running} =    Search documents
    ${rc} =    Execute Command    runagent -m ${module_id} systemctl --user stop privatebin.service
    ...    return_rc=True  return_stdout=False
    Should Be Equal As Integers    ${rc}  0
    ${stopped} =    Search documents
    Should Not Be True    ${stopped}[running]
    Should Be Equal    ${stopped}[documents]    ${running}[documents]
    Should Be Equal    ${stopped}[total]    ${running}[total]
    Removal is refused    ${document_id}    privatebin_not_running
    ${rc} =    Execute Command    runagent -m ${module_id} systemctl --user start privatebin.service
    ...    return_rc=True  return_stdout=False
    Should Be Equal As Integers    ${rc}  0
    Wait Until Keyword Succeeds    20 times    3 seconds
    ...    PrivateBin answers
    Find one document    ${document_id}
    Read the stored document
    [Teardown]    Execute Command    runagent -m ${module_id} systemctl --user start privatebin.service

Check if no ID is in the journal
    ${id}    ${ct} =    Store a document    203.0.113.65
    ${cursor} =    Execute Command    journalctl -n 1 --show-cursor | sed -n 's/^-- cursor: //p'
    Should Not Be Empty    ${cursor}
    # Open no document from here: the web server may log its address
    Search documents
    Find one document    ${id}
    Remove a document    ${id}
    Removal is refused    ${id}    document_not_found
    Run task    module/${module_id}/remove-document    {"id":"${id[0:15]}"}
    ...    decode_json=${FALSE}    rc_expected=10
    ${rc} =    Execute Command    runagent -m ${module_id} systemctl --user stop privatebin.service
    ...    return_rc=True  return_stdout=False
    Should Be Equal As Integers    ${rc}  0
    Removal is refused    ${document_id}    privatebin_not_running
    ${rc} =    Execute Command    runagent -m ${module_id} systemctl --user start privatebin.service
    ...    return_rc=True  return_stdout=False
    Should Be Equal As Integers    ${rc}  0
    Wait Until Keyword Succeeds    20 times    3 seconds
    ...    PrivateBin answers
    ${uid} =    Execute Command    id -u ${module_id}
    # JSON output: the command line journald adds to a line is searched too
    ${journal} =    Set Variable    journalctl --all --no-pager -o json --after-cursor='${cursor}' _UID=${uid}
    # An empty journal must not pass
    Wait Until Keyword Succeeds    10 times    2 seconds
    ...    Journal names the removal    ${journal}
    # The short ID is the start of the full one: this search covers both
    FOR    ${searched}    IN    ${id[0:15]}    ${document_id}
        ${count} =    Execute Command    ${journal} | grep -c -F '${searched}'
        Should Be Equal As Integers    ${count}    0
    END
    [Teardown]    Execute Command    runagent -m ${module_id} systemctl --user start privatebin.service

Check if the user domain is installed
    ${response} =    Run task    add-internal-provider    {"image":"openldap","node":1}
    Set Suite Variable    ${ldap_id}    ${response['module_id']}
    Run task    module/${ldap_id}/configure-module
    ...    {"domain":"${USER_DOMAIN}","admuser":"admin","admpass":"Nethesis,1234","provision":"new-domain"}
    Run task    module/${ldap_id}/add-user
    ...    {"user":"alice","display_name":"Alice","password":"Nethesis,1234"}
    ${config} =    Run task    module/${module_id}/get-configuration    {}
    Should Contain    ${config}[ldap_domain_list]    ${USER_DOMAIN}

Check if creation asks for a login
    Execute Command    rm -f ${COOKIES}
    ${ldap_config} =    Evaluate    $BASE_CONFIG.replace('"ldap_domain":""', '"ldap_domain":"%s"' % $USER_DOMAIN)
    Run task    module/${module_id}/configure-module    {${ldap_config}}
    Wait Until Keyword Succeeds    20 times    3 seconds
    ...    Editor asks for a login
    # The login replaces the delay: users behind the same NAT must not block each other
    ${conf} =    Execute Command    runagent -m ${module_id} grep -E "^limit" privatebin/conf.php
    Should Contain    ${conf}    limit = 0
    ${login_page} =    Curl status    /_auth/login
    Should Be Equal    ${login_page.strip()}    200
    ${post} =    Curl status    /    -H 'X-Requested-With: JSONHttpRequest' --data '{"v":2,"ct":"x"}'
    Should Be Equal    ${post.strip()}    401

Check if a document link opens without login
    ${status} =    Curl status    /?0123456789abcdef
    Should Be Equal    ${status.strip()}    200
    ${status} =    Curl status    /js/privatebin.js
    Should Be Equal    ${status.strip()}    200

Check if an unknown user domain is rejected
    ${bad_config} =    Evaluate    $BASE_CONFIG.replace('"ldap_domain":""', '"ldap_domain":"unknown.ns8-ci.test"')
    ${output} =    Run task    module/${module_id}/configure-module    {${bad_config}}
    ...    decode_json=${FALSE}    rc_expected=2
    Should Contain    ${output}    ldap_domain_unknown

Check if a login without JSON is refused
    ${status} =    Curl status    /_auth/api/login
    ...    -X POST -H 'Content-Type: text/plain' --data '{"username":"alice","password":"Nethesis,1234"}'
    Should Be Equal    ${status.strip()}    415

Check if a wrong password is refused
    ${status} =    Log in to PrivateBin    alice    wrong-password
    Should Be Equal    ${status}    401
    ${output} =    Execute Command    journalctl --since -5min --no-pager | grep -c "login failed user='alice'"
    Should Be True    ${output} >= 1

Check if a logged in user can create documents
    ${status} =    Log in to PrivateBin    alice    Nethesis,1234
    Should Be Equal    ${status}    200
    Editor is open
    ${answer} =    Execute Command
    ...    curl -sk --resolve ${TEST_HOST}:443:127.0.0.1 -b ${COOKIES} -H 'X-Requested-With: JSONHttpRequest' --data '{"v":2,"ct":"x"}' https://${TEST_HOST}/
    Should Contain    ${answer}    Invalid data

Check if logging out closes the editor
    Curl status    /_auth/api/logout    -X POST
    Editor asks for a login

Check if repeated failures are blocked
    FOR    ${i}    IN RANGE    10
        Log in to PrivateBin    alice    wrong-password
    END
    ${status} =    Log in to PrivateBin    alice    Nethesis,1234
    Should Be Equal    ${status}    429

Check if creation is open again without a domain
    Run task    module/${module_id}/configure-module    {${BASE_CONFIG}}
    Wait Until Keyword Succeeds    20 times    3 seconds
    ...    Editor is open
    Execute Command    rm -f ${COOKIES}

Take screenshots of the module pages
    [Documentation]    Capture what cluster-admin shows, for the software center
    ...                entry. Tagged ui: the shared runner skips it unless
    ...                RUN_UI_TESTS is true, since it needs a browser.
    [Tags]    ui
    # Creation is open to the Internet here: the pictures must not show that warning
    Run task    module/${module_id}/configure-module    {${BASE_CONFIG.replace('"private_creators":false', '"private_creators":true')}}
    Wait Until Keyword Succeeds    20 times    3 seconds
    ...    PrivateBin answers
    Import Library    Browser
    New Browser    chromium    headless=True
    New Context    ignoreHTTPSErrors=True    viewport={'width': 1280, 'height': 900}
    Login to cluster-admin
    Go To    https://${NODE_ADDR}/cluster-admin/#/apps/${module_id}
    Wait For Elements State    iframe >>> h2 >> text="Status"    visible    timeout=10s
    # The health section shows once the configuration is read
    Wait For Elements State    iframe >>> h4 >> text="PrivateBin health"    visible    timeout=20s
    # The page fills itself from several tasks: let them land
    Sleep    5s
    Take Screenshot    filename=${OUTPUT DIR}/browser/screenshot/1._Status.png
    Go To    https://${NODE_ADDR}/cluster-admin/#/apps/${module_id}?page=documents
    Wait For Elements State    iframe >>> h2 >> text="Documents"    visible    timeout=10s
    Sleep    5s
    Take Screenshot    filename=${OUTPUT DIR}/browser/screenshot/2._Documents.png
    Go To    https://${NODE_ADDR}/cluster-admin/#/apps/${module_id}?page=settings
    Wait For Elements State    iframe >>> h2 >> text="Settings"    visible    timeout=10s
    Sleep    5s
    Take Screenshot    filename=${OUTPUT DIR}/browser/screenshot/3._Settings.png
    Go To    https://${NODE_ADDR}/cluster-admin/#/apps/${module_id}?page=about
    Wait For Elements State    iframe >>> h2 >> text="About"    visible    timeout=10s
    Sleep    5s
    Take Screenshot    filename=${OUTPUT DIR}/browser/screenshot/4._About.png
    Close Browser

Check if the purge timer is active
    ${output}  ${rc} =    Execute Command    runagent -m ${module_id} systemctl --user is-active privatebin-purge.timer
    ...    return_rc=True
    Should Be Equal As Integers    ${rc}  0
    ${output}  ${rc} =    Execute Command    runagent -m ${module_id} systemctl --user start privatebin-purge.service
    ...    return_rc=True
    Should Be Equal As Integers    ${rc}  0

Check if a failed cleanup is reported
    # A paused container keeps its unit active, so the purge runs and podman exec fails
    ${rc} =    Execute Command    runagent -m ${module_id} podman pause privatebin-app
    ...    return_rc=True  return_stdout=False
    Should Be Equal As Integers    ${rc}  0
    ${rc} =    Execute Command    runagent -m ${module_id} systemctl --user start privatebin-purge.service
    ...    return_rc=True  return_stdout=False
    Should Not Be Equal As Integers    ${rc}  0
    ${health} =    Get health
    Should Be Equal    ${health}[cleanup][failed]    ${TRUE}
    ${rc} =    Execute Command    runagent -m ${module_id} podman unpause privatebin-app
    ...    return_rc=True  return_stdout=False
    Should Be Equal As Integers    ${rc}  0
    ${rc} =    Execute Command    runagent -m ${module_id} systemctl --user start privatebin-purge.service
    ...    return_rc=True  return_stdout=False
    Should Be Equal As Integers    ${rc}  0
    ${health} =    Get health
    Should Be Equal    ${health}[cleanup][failed]    ${FALSE}
    [Teardown]    Execute Command    runagent -m ${module_id} podman unpause privatebin-app

Check if privatebin is removed correctly
    ${rc} =    Execute Command    remove-module --no-preserve ${module_id}
    ...    return_rc=True  return_stdout=False
    Should Be Equal As Integers    ${rc}  0

Check if the user domain is removed correctly
    Run task    remove-internal-domain    {"domain":"${USER_DOMAIN}"}
