"""Tiny builder for AutomationEdge Process Studio .psw / .psp XML (shapes from the ae-workflow-gen references)."""
from __future__ import annotations

import itertools
from dataclasses import dataclass, field

STAMP = "2026&#x2f;12&#x2f;14 12&#x3a;00&#x3a;00.000"
NO_ERR = {"FilterRows", "MemoryGroupBy", "SortRows", "SwitchCase", "SetPSVariables", "Dummy", "Delay", "LoopStart",
          "LoopContinue", "LoopBreak", "Try", "StartWorkflow", "SetWorkflowResult"}


def enc(s) -> str:
    if s is None:
        return ""
    s = str(s)
    out = []
    for ch in s:
        if ch == "&": out.append("&amp;")
        elif ch == "<": out.append("&lt;")
        elif ch == ">": out.append("&gt;")
        elif ch == '"': out.append("&#x22;")
        elif ch == "\r": continue
        elif ch == "\n": out.append("&#xd;&#xa;")
        elif ch == "/": out.append("&#x2f;")
        elif ch == "$": out.append("&#x24;")
        elif ch == "{": out.append("&#x7b;")
        elif ch == "}": out.append("&#x7d;")
        elif ch == ":": out.append("&#x3a;")
        elif ch == "=": out.append("&#x3d;")
        else: out.append(ch)
    return "".join(out)


def tag(name, value=None) -> str:
    if value is None or value == "":
        return f"<{name}/>"
    return f"<{name}>{enc(value)}</{name}>"


def param_xml(p: dict) -> str:
    return ("<parameter>" + tag("name", p["name"]) + tag("description", p.get("label", p["name"])) +
            tag("param_description", p.get("help", "")) + tag("type", p.get("type", "String")) +
            tag("uiControlType", p.get("ui", "SingleSelectList" if p.get("type") == "Credential" else "TextBox")) +
            tag("list_of_values", p.get("values", "")) + tag("valueSeparator", "," if p.get("values") else "") +
            "<queryName/><queryMappings/>" + tag("default_value", p.get("default", "")) +
            tag("secret", "Y" if p.get("secret") else "N") + tag("optional", "Y" if p.get("optional", True) else "N") +
            tag("runtime", "Y" if p.get("runtime") else "N") + "</parameter>")


def notepad(text: str, x: int, y: int) -> str:
    lines = text.split("\n")
    w = min(900, max(len(l) for l in lines) * 8 + 24)
    h = len(lines) * 18 + 24
    return ("<notepad>" + tag("note", text) + f"<xloc>{x}</xloc><yloc>{y}</yloc><width>{w}</width><heigth>{h}</heigth>"
            "<fontname>Segoe UI</fontname><fontsize>11</fontsize><fontbold>N</fontbold><fontitalic>N</fontitalic>"
            "<fontcolorred>0</fontcolorred><fontcolorgreen>0</fontcolorgreen><fontcolorblue>0</fontcolorblue>"
            "<backgroundcolorred>255</backgroundcolorred><backgroundcolorgreen>240</backgroundcolorgreen><backgroundcolorblue>220</backgroundcolorblue>"
            "<bordercolorred>100</bordercolorred><bordercolorgreen>100</bordercolorgreen><bordercolorblue>100</bordercolorblue>"
            "<drawshadow>Y</drawshadow><shadow_size>5</shadow_size></notepad>")


# ============================================================================ workflow (.psw)
@dataclass
class Step:
    name: str
    type: str
    config: str
    x: int = 0
    y: int = 0


@dataclass
class Psw:
    name: str
    description: str
    note: str
    params: list = field(default_factory=list)
    steps: list = field(default_factory=list)
    hops: list = field(default_factory=list)
    errors: list = field(default_factory=list)
    _lane_x: dict = field(default_factory=dict)

    # ---------- layout
    def add(self, name: str, type_: str, config: str, lane: int = 0, col: int | None = None) -> str:
        if any(s.name == name for s in self.steps):
            raise ValueError(f"{self.name}: duplicate step {name}")
        c = col if col is not None else self._lane_x.get(lane, 0)
        self._lane_x[lane] = c + 1
        self.steps.append(Step(name, type_, config, 64 + 150 * c, 96 + 130 * lane))
        return name

    def at(self, lane: int, col: int) -> None:
        self._lane_x[lane] = col

    def col(self, lane: int = 0) -> int:
        return self._lane_x.get(lane, 0)

    def hop(self, a: str, b: str, visible: bool = True) -> None:
        if (a, b, visible) not in self.hops:
            self.hops.append((a, b, visible))

    def chain(self, *names: str) -> None:
        for a, b in zip(names, names[1:]):
            self.hop(a, b)

    def type_of(self, name: str) -> str:
        return next(s.type for s in self.steps if s.name == name)

    def protect(self, pair: str, catch: str, members: list[str]) -> None:
        """Try/Catch triple wiring (TC6) for every member that supports error handling."""
        for m in members:
            t = self.type_of(m)
            if t in NO_ERR:
                continue
            if t == "WorkflowExecutor" and "<executeErrorPath>Y" in next(s.config for s in self.steps if s.name == m):
                pass
            self.hops.append((m, catch, False))
            self.errors.append((m, catch, pair))

    # ---------- serialisation
    def xml(self) -> str:
        params = "".join(param_xml(p) for p in self.params)
        order = "".join(f"<hop>{tag('from', a)}{tag('to', b)}<enabled>Y</enabled><visible>{'Y' if v else 'N'}</visible></hop>"
                        for a, b, v in self.hops)
        steps = "".join(step_xml(s) for s in self.steps)
        errs = "".join(
            f"<error>{tag('source_step', s)}{tag('target_step', t)}<is_enabled>Y</is_enabled>"
            f"<nr_valuename>{p}_NumberOfErrors</nr_valuename><descriptions_valuename>{p}_ErrorDescription</descriptions_valuename>"
            f"<fields_valuename>{p}_ErrorField</fields_valuename><codes_valuename>{p}_ErrorCode</codes_valuename>"
            f"<max_errors/><max_pct_errors/><min_pct_rows/><custom_error_field>{p}_CustomError</custom_error_field></error>"
            for s, t, p in self.errors)
        maxy = max(s.y for s in self.steps) if self.steps else 200
        return ('<?xml version="1.0" encoding="UTF-8"?>\n<transformation><info>' + tag("name", self.name) +
                tag("description", self.description) + "<extended_description/><trans_version/><trans_type>Normal</trans_type>"
                f"<created_user>PS Copilot</created_user><created_date>{STAMP}</created_date><modified_user>-</modified_user>"
                f"<modified_date>{STAMP}</modified_date><fileHash>00000000000000000000000000000000</fileHash>"
                "<stepEntryHash>00000000000000000000000000000000</stepEntryHash><format_version>2</format_version>"
                f"<directory>&#x2f;</directory><parameters>{params}</parameters><parameterConfiguration><grouping></grouping>"
                "</parameterConfiguration><singleColumnLayout>Y</singleColumnLayout><ps_variables></ps_variables><logging_table>"
                "</logging_table><size_rowset>10000</size_rowset><unique_connections>N</unique_connections><feedback_shown>Y</feedback_shown>"
                "<feedback_size>50000</feedback_size><partitionschemas></partitionschemas><slaveservers></slaveservers>"
                "<clusterschemas></clusterschemas><key_for_session_key>H4sIAAAAAAAA&#x2f;wMAAAAAAAAAAAA&#x3d;</key_for_session_key>"
                f"<is_key_private>N</is_key_private></info><order>{order}</order>{steps}"
                f"<step_error_handling>{errs}</step_error_handling><slave-step-copy-partition-distribution>"
                "</slave-step-copy-partition-distribution><slave_workflow>N</slave_workflow><groups></groups>"
                f"<notepads>{notepad(self.note, 64, maxy + 150)}</notepads></transformation>\n")


def step_xml(s: Step) -> str:
    return (f"<step>{tag('name', s.name)}{tag('type', s.type)}<description/><customErrorMessage/><distribute>Y</distribute>"
            "<custom_distribution/><copies>1</copies><partitioning><method>none</method><schema_name/></partitioning>"
            f"{s.config}<cluster_schema/><remotesteps><input></input><output></output></remotesteps>"
            f"<GUI><xloc>{s.x}</xloc><yloc>{s.y}</yloc><draw>Y</draw></GUI></step>")


# ---------------------------------------------------------------------------- step configs
def c_mjsv(script: str, out_fields: list[str]) -> str:
    fields = "".join(f"<field>{tag('name', f.rstrip('!'))}{tag('rename', f.rstrip('!'))}<type>String</type><length>-1</length>"
                     f"<precision>-1</precision><replace>{'Y' if f.endswith('!') else 'N'}</replace></field>" for f in out_fields)
    return ("<compatible>N</compatible><optimizationLevel>9</optimizationLevel><jsScripts><jsScript><jsScript_type>0</jsScript_type>"
            f"<jsScript_name>Script 1</jsScript_name>{tag('jsScript_script', script)}</jsScript></jsScripts><fields>{fields}</fields>")


def c_arc(method: str, url: str, prefix: str, auth: tuple = ("NONE",), body: tuple = ("NONE",), headers: list | None = None,
          timeout: int = 60) -> str:
    a = auth[0]
    if a == "BEARER_TOKEN":
        auth_xml = f"<authType>BEARER_TOKEN</authType><authUsername/><authPass>Encrypted </authPass>{tag('bearerToken', auth[1])}"
    elif a == "BASIC":
        auth_xml = f"<authType>BASIC</authType>{tag('authUsername', auth[1])}{tag('authPass', auth[2])}<bearerToken/>"
    else:
        auth_xml = "<authType>NONE</authType><authUsername/><authPass>Encrypted </authPass><bearerToken/>"
    hdrs = [("Accept", "application/json", None)] + (headers or [])
    hx = "".join(f"<parameter><keyType/>{tag('key', k)}{tag('value', v)}{tag('valueField', vf)}<desc/></parameter>" for k, v, vf in hdrs)
    b = body[0]
    if b == "FROM_FIELD":
        body_xml = ("<reqBodyType>FROM_FIELD</reqBodyType><reqBodyFieldContentType>JSON &#x28;application&#x2f;json&#x29;"
                    f"</reqBodyFieldContentType>{tag('reqBodyField', body[1])}")
    elif b == "URL_ENCODE":
        ps = "".join(f"<parameter><keyType/>{tag('key', k)}{tag('value', v)}<valueField/><desc/></parameter>" for k, v in body[1])
        body_xml = f"<reqBodyType>URL_ENCODE</reqBodyType>{ps}"
    else:
        body_xml = "<reqBodyType>NONE</reqBodyType>"
    return (f"{tag('httpMethod', method)}{tag('url', url)}<requestTimeoutSeconds>{timeout}</requestTimeoutSeconds>"
            "<sslProxy><ignoreSslVerification>N</ignoreSslVerification><trustStoreFilePath/><trustStorePass>Encrypted </trustStorePass>"
            "<keyStoreFilePath/><keyStorePass>Encrypted </keyStorePass><useSystemProxy>N</useSystemProxy><proxyType>http</proxyType>"
            "<proxyHost/><proxyPort/><proxyUsername/><proxyPass>Encrypted </proxyPass><nonProxyHosts/></sslProxy>"
            f"<auth>{auth_xml}</auth><requestParameters></requestParameters><requestHeaders>{hx}</requestHeaders>"
            f"<requestBody>{body_xml}</requestBody><responseBody>"
            f"{tag('httpRespStatusField', prefix + '_status')}{tag('httpRespTimeField', prefix + '_ms')}"
            f"{tag('httpRespHeadersField', prefix + '_headers')}{tag('httpRespCookiesField', prefix + '_cookies')}"
            f"{tag('httpRespBodyField', prefix + '_body')}{tag('httpRespOutputFileField', prefix + '_file')}"
            "<addHttpRespFileToResult>N</addHttpRespFileToResult></responseBody>")


def c_json_input(value_field: str, fields: list[tuple[str, str]]) -> str:
    fx = "".join(f"<field>{tag('name', n)}{tag('path', p)}<type>String</type><format/><currency/><decimal/><group/>"
                 "<length>-1</length><precision>-1</precision><trim_type>none</trim_type><repeat>N</repeat></field>" for n, p in fields)
    return ("<include>N</include><include_field/><rownum>N</rownum><addresultfile>N</addresultfile><readurl>N</readurl>"
            "<removeSourceField>N</removeSourceField><IsIgnoreEmptyFile>Y</IsIgnoreEmptyFile><doNotFailIfNoFile>Y</doNotFailIfNoFile>"
            "<ignoreMissingPath>Y</ignoreMissingPath><rownum_field/><file><name/><filemask/><exclude_filemask/>"
            f"<file_required>N</file_required><include_subfolders>N</include_subfolders></file><fields>{fx}</fields><limit>0</limit>"
            f"<IsInFields>Y</IsInFields><IsAFile>N</IsAFile>{tag('valueField', value_field)}<shortFileFieldName/><pathFieldName/>"
            "<hiddenFieldName/><lastModificationTimeFieldName/><uriNameFieldName/><rootUriNameFieldName/><extensionFieldName/>"
            "<sizeFieldName/>")


def c_filter(field_: str, value: str, true_to: str, false_to: str) -> str:
    return (f"{tag('send_true_to', true_to)}{tag('send_false_to', false_to)}<compare><condition><negated>N</negated>"
            f"{tag('leftvalue', field_)}<function>&#x3d;</function><rightvalue/><value><name>constant</name><type>String</type>"
            f"{tag('text', value)}<length>-1</length><precision>-1</precision><isnull>N</isnull><mask/></value></condition></compare>")


def c_switch(field_: str, cases: list[tuple[str, str]], default: str) -> str:
    cx = "".join(f"<case>{tag('value', v)}{tag('target_step', t)}</case>" for v, t in cases)
    return (f"{tag('fieldname', field_)}<use_contains>N</use_contains><case_value_type>String</case_value_type>"
            f"<case_value_format/><case_value_decimal/><case_value_group/>{tag('default_target_step', default)}"
            f"<cases>{cx}</cases><enable_case_match_logging>Y</enable_case_match_logging>")


def c_spsv(pairs: list[tuple[str, str]]) -> str:
    vx = "".join(f"<variable>{tag('fieldName', f)}{tag('variableName', v)}{tag('displayName', 'Global.' + v)}<defaultValue/>"
                 "<variableScope>GLOBAL</variableScope></variable>" for f, v in pairs)
    return f"<variables>{vx}</variables><isRowReceived>Y</isRowReceived><failIfNoFieldFound>N</failIfNoFieldFound>"


def c_swr(success: str, status: str, message: str) -> str:
    return (f"{tag('success', success)}{tag('status', status)}{tag('message', message)}<operationsTotal>0</operationsTotal>"
            "<operationsPerformed>0</operationsPerformed><attribute1/><attribute2/><attribute3/><attribute4/><attribute5/>"
            "<attribute6/><fileNames/><failureReason>UNKNOWN</failureReason><outputFields></outputFields>")


def c_try(pair: str) -> str:
    return tag("tryCatchPairName", pair)


def c_catch(pair: str, ok_to: str, err_to: str) -> str:
    return ("<nrErrorsField/><errorDespField>f_error</errorDespField><errorFieldField/><errorCodeField/><customErrorField/>"
            f"<errorStepNameField>f_error_step</errorStepNameField><use_contains>N</use_contains>{tag('tryCatchPairName', pair)}"
            f"{tag('default_target_step', ok_to)}{tag('default_target_error_step', err_to)}<cases></cases><fields></fields>")


def c_wexec(file: str, mappings: list[tuple[str, str | None, str | None]], output_to: str) -> str:
    mx = "".join(f"<variablemapping>{tag('variable', v)}{tag('field', f)}{tag('input', i)}<description/></variablemapping>"
                 for v, f, i in mappings)
    return ("<specification_method>filename</specification_method><trans_object_id/><trans_name/>"
            f"{tag('filename', '${Internal.Entry.Current.Directory}/' + file)}<directory_path/><group_size>1</group_size>"
            "<group_field/><group_time/><executeErrorPath>Y</executeErrorPath>"
            f"<parameters>{mx}<inherit_all_vars>Y</inherit_all_vars></parameters><execution_result_target_step/>"
            "<execution_time_field/><execution_result_field/><execution_errors_field/><execution_lines_read_field/>"
            "<execution_lines_written_field/><execution_lines_input_field/><execution_lines_output_field/>"
            "<execution_lines_rejected_field/><execution_lines_updated_field/><execution_lines_deleted_field/>"
            "<execution_files_retrieved_field/><execution_exit_status_field/><execution_log_text_field/>"
            "<execution_log_channelid_field/><result_rows_target_step/><result_files_target_step/>"
            f"<result_files_file_name_field/>{tag('executors_output_step', output_to)}<set_logfile>N</set_logfile><logfile/>"
            "<logext/><add_date>N</add_date><add_time>N</add_time><loglevel>Basic</loglevel><set_append_logfile>N</set_append_logfile>"
            "<create_parent_folder>N</create_parent_folder><sharedWorkflowID>0</sharedWorkflowID>")


SN_AUTH = ("<grantType>Basic Auth</grantType><clientID/><acceptClientSecretAsTextVar>N</acceptClientSecretAsTextVar><clientSecret/>"
           "<acceptRefreshTokenAsTextVar>N</acceptRefreshTokenAsTextVar><refreshToken/>"
           + tag("snServer", "${P_SN_Instance_URL}") + tag("snUserName", "${P_SN_Credential.Username}")
           + "<acceptValueAsTextVar>Y</acceptValueAsTextVar>" + tag("snPassword", "${P_SN_Credential.Password}"))


def _snfields(fields: list[tuple[str, str]]) -> str:
    return "".join(f"<snformfield>{tag('staticFieldName', s)}<variableFieldName/>{tag('fieldValue', f)}</snformfield>" for s, f in fields)


def c_sn_insert(table: str, fields: list[tuple[str, str]], out_prefix: str) -> str:
    return (SN_AUTH + tag("snFormName", table) + "<acceptFieldsAsJSON>N</acceptFieldsAsJSON><jsonField/>"
            f"<inputFields>{_snfields(fields)}</inputFields>{tag('recordNumber', out_prefix + '_number')}"
            f"{tag('sysId', out_prefix + '_sys_id')}{tag('result', out_prefix + '_result')}")


def c_sn_update(table: str, crit_field: str, crit_value: str, fields: list[tuple[str, str]]) -> str:
    return (SN_AUTH + tag("snFormName", table) + tag("snCriteriaField", crit_field) + tag("snCriteriaValue", crit_value) +
            f"<acceptFieldsAsJSON>N</acceptFieldsAsJSON><jsonField/><inputFields>{_snfields(fields)}</inputFields>")


def c_mgb(group: str, aggs: list[tuple[str, str, str]]) -> str:
    # (aggregate, subject, type[, separator]) - CONCAT_STRING joins with the separator (JSON fragments use "|~|")
    fx = "".join(f"<field>{tag('aggregate', x[0])}{tag('subject', x[1])}{tag('type', x[2])}{tag('valuefield', x[3]) if len(x) > 3 else '<valuefield/>'}</field>"
                 for x in aggs)
    return f"<give_back_row>Y</give_back_row><group><field>{tag('name', group)}</field></group><fields>{fx}</fields>"


def c_sort(field_: str) -> str:
    return ("<directory>&#x25;&#x25;java.io.tmpdir&#x25;&#x25;</directory><prefix>srt</prefix><sort_size>1000000</sort_size>"
            "<free_memory/><compress>N</compress><compress_variable/><unique_rows>N</unique_rows>"
            f"<fields><field>{tag('name', field_)}<ascending>Y</ascending><case_sensitive>N</case_sensitive>"
            "<collator_enabled>N</collator_enabled><collator_strength>0</collator_strength><presorted>N</presorted></field></fields>")


def c_delay(timeout: str, scale: str = "seconds") -> str:
    return tag("timeout", timeout) + tag("scaletime", scale)


def c_mail(server: str, port: str) -> str:
    return ("<connectiontimeout/><timeout/><writetimeout/><TLSv1_0>N</TLSv1_0><TLSv1_1>N</TLSv1_1><TLSv1_2>N</TLSv1_2>"
            f"<TLSv1_3>N</TLSv1_3>{tag('server', server)}{tag('port', port)}<useProxy>N</useProxy>"
            "<destination>f_to</destination><destinationCc>f_cc</destinationCc><destinationBCc/><replyToAddresses/>"
            "<replyto>f_from</replyto><replytoname>f_from_name</replytoname><subject>f_subject</subject><include_date>N</include_date>"
            "<include_subfolders>N</include_subfolders><zipFilenameDynamic>N</zipFilenameDynamic><isFilenameDynamic>N</isFilenameDynamic>"
            "<attachContentFromField>N</attachContentFromField><attachContentField/><attachContentFileNameField/><dynamicFieldname/>"
            "<dynamicWildcard/><dynamicZipFilename/><sourcefilefoldername/><sourcewildcard/><contact_person/><contact_phone/>"
            "<comment>f_body</comment><include_files>N</include_files><zip_files>N</zip_files><zip_name/><zip_limit_size>0</zip_limit_size>"
            "<use_auth>N</use_auth><use_secure_auth>N</use_secure_auth><auth_user/><accept_text_var_value>Y</accept_text_var_value>"
            "<auth_password/><only_comment>Y</only_comment><use_HTML>N</use_HTML><use_Priority>N</use_Priority><encoding>UTF-8</encoding>"
            "<priority>normal</priority><importance>normal</importance><sensitivity>normal</sensitivity>"
            "<secureconnectiontype>SSL</secureconnectiontype><embeddedimages></embeddedimages>")


def c_loopstart(loop: str, true_to: str, false_to: str, flag_field: str) -> str:
    return (f"{tag('loopName', loop)}{tag('send_true_to', true_to)}{tag('send_false_to', false_to)}"
            "<conditionLoopEnabled>CONDITIONAL</conditionLoopEnabled><counterField/><counterValue/>"
            f"<compare><condition><negated>N</negated>{tag('leftvalue', flag_field)}<function>&#x3d;</function><rightvalue/>"
            "<value><name>constant</name><type>Boolean</type><text>Y</text><length>-1</length><precision>-1</precision>"
            "<isnull>N</isnull><mask/></value></condition></compare>"
            f"<additionalFields><field>{tag('name', flag_field)}<type>Boolean</type><defaultValue>true</defaultValue>"
            "<setEmptyString>N</setEmptyString><format/></field></additionalFields>")


# ============================================================================ process (.psp)
@dataclass
class Psp:
    name: str
    description: str
    note: str
    params: list = field(default_factory=list)
    entries: list = field(default_factory=list)
    hops: list = field(default_factory=list)

    def add(self, name: str, type_: str, config: str, x: int, y: int) -> str:
        if any(e[0] == name for e in self.entries):
            raise ValueError(f"duplicate entry {name}")
        self.entries.append((name, type_, config, x, y))
        return name

    def hop(self, a: str, b: str, kind: str = "ok") -> None:
        self.hops.append((a, b, kind))

    def xml(self) -> str:
        params = "".join(param_xml(p) for p in self.params)
        ents = "".join(f"<entry>{tag('name', n)}<description/>{tag('type', t)}{c}<parallel>N</parallel><draw>Y</draw><nr>0</nr>"
                       f"<xloc>{x}</xloc><yloc>{y}</yloc></entry>" for n, t, c, x, y in self.entries)
        hx = ""
        for a, b, k in self.hops:
            unc, ev = ("Y", "Y") if k == "always" else ("N", "Y") if k == "ok" else ("N", "N")
            hx += (f"<hop>{tag('from', a)}{tag('to', b)}<from_nr>0</from_nr><to_nr>0</to_nr><enabled>Y</enabled><visible>Y</visible>"
                   f"<evaluation>{ev}</evaluation><unconditional>{unc}</unconditional></hop>")
        maxy = max(e[4] for e in self.entries)
        return ('<?xml version="1.0" encoding="UTF-8"?>\n<job><directory>&#x2f;</directory><created_user>PS Copilot</created_user>'
                f"<created_date>{STAMP}</created_date><modified_user>-</modified_user><modified_date>{STAMP}</modified_date>"
                "<fileHash>00000000000000000000000000000000</fileHash><stepEntryHash>00000000000000000000000000000000</stepEntryHash>"
                f"<format_version>2</format_version><parameters>{params}</parameters><parameterConfiguration><grouping></grouping>"
                "</parameterConfiguration><singleColumnLayout>Y</singleColumnLayout><ps_variables></ps_variables><logging_table>"
                "<connection/><schema/><timeout_days/><interval/><size_limit_lines/></logging_table>"
                f"<entries>{ents}</entries><hops>{hx}</hops><notepads>{notepad(self.note, 64, maxy + 120)}</notepads><groups></groups>"
                f"{tag('name', self.name)}{tag('description', self.description)}<process_version/></job>\n")


def e_start() -> str:
    return ("<start>Y</start><dummy>N</dummy><repeat>N</repeat><schedulerType>0</schedulerType><intervalSeconds>0</intervalSeconds>"
            "<intervalMinutes>60</intervalMinutes><hour>12</hour><minutes>0</minutes><weekDay>1</weekDay><DayOfMonth>1</DayOfMonth>")


def e_workflow(file: str, params: list[tuple[str, str]] | None = None) -> str:
    px = "".join(f"<parameter>{tag('name', n)}<stream_name/>{tag('value', v)}<description/></parameter>" for n, v in (params or []))
    return ("<specification_method>filename</specification_method><trans_object_id/>"
            f"{tag('filename', '${Internal.Entry.Current.Directory}/' + file)}<transname/><arg_from_previous>N</arg_from_previous>"
            "<params_from_previous>N</params_from_previous><exec_per_row>N</exec_per_row><clear_rows>N</clear_rows>"
            "<clear_files>N</clear_files><set_logfile>N</set_logfile><logfile/><logext/><add_date>N</add_date><add_time>N</add_time>"
            "<loglevel>Basic</loglevel><set_append_logfile>N</set_append_logfile><create_parent_folder>N</create_parent_folder>"
            f"<parameters><pass_all_parameters>Y</pass_all_parameters>{px}</parameters><sharedWorkflowID>0</sharedWorkflowID>")


def e_simple_eval(variable: str, cond: str, value: str) -> str:
    return (f"<valuetype>variable</valuetype><fieldname/>{tag('variablename', variable)}<fieldtype>string</fieldtype><mask/>"
            f"{tag('comparevalue', value)}<minvalue/><maxvalue/>{tag('successcondition', cond)}"
            "<successnumbercondition>equal</successnumbercondition><successbooleancondition>false</successbooleancondition>"
            "<successwhenvarset>N</successwhenvarset>")


def e_set_vars(pairs: list[tuple[str, str]]) -> str:
    fx = "".join(f"<field>{tag('variable_name', n)}{tag('variable_value', v)}<variable_type>ROOT_PROCESS</variable_type></field>"
                 for n, v in pairs)
    return f"<replacevars>Y</replacevars><filename/><file_variable_type>ROOT_PROCESS</file_variable_type><fields>{fx}</fields>"


def e_result(success: str, status: str, message: str) -> str:
    return (f"{tag('success', success)}{tag('status', status)}{tag('message', message)}<failureReason>UNKNOWN</failureReason>"
            "<operationsTotal>0</operationsTotal><operationsPerformed>0</operationsPerformed><attribute1/><attribute2/><attribute3/>"
            "<attribute4/><attribute5/><attribute6/><fileNames/><outputFields/>")


counter = itertools.count(1)
