import {Pagination} from "../Pagination";
import {RefreshButton} from "../RefreshButton";
import {displayTimestamp} from "../dateFormat";
import {waitForOperation} from "../files/sourceRequest";
import {notify} from "../notifications";
import {PasswordField,Switch} from "./SettingFields";
import {useState,useEffect} from "react";
import {Box,Button,Text,Stack,Flex,Input,Heading} from "@chakra-ui/react";
import {apiRequest} from "../api";
import {Modal} from "../Modal";
import {NoticeTypes} from "./NoticeTypes";
import {FeatureIcon} from "../FeatureIcon";
import {NotificationProviderIcon} from "./NotificationProviderIcon";
import "./feature-settings.css";
import "./notification-fields.css";
const EMPTY_TYPES:string[]=[];
function deliveryLabel(value:string){return value.replace(/[_:-]+/g," ").replace(/\b\w/g,c=>c.toUpperCase())}
function DeliveryHistory(){
 const [rows,setRows]=useState<Array<{ts:number;provider:string;event:string;status:string;attempts:number}>>([]);
 const [size,setSize]=useState(20),[page,setPage]=useState(0),[total,setTotal]=useState(0);
 const [error,setError]=useState("");
 const [loading,setLoading]=useState(true);
 async function load(){setLoading(true);setError("");try{const result=await apiRequest<{items:typeof rows;total:number}|typeof rows>("settings/notification-deliveries?limit="+size+"&page="+page);if(Array.isArray(result)){const legacy=await apiRequest<typeof rows>("settings/notification-deliveries?limit=100");setRows(legacy.slice(page*size,(page+1)*size));setTotal(legacy.length)}else{setRows(result.items);setTotal(result.total)}}catch(e){setError((e as Error).message)}finally{setLoading(false)}}
 useEffect(()=>{void load()},[size,page]);
 return <Box className="delivery-history" borderWidth="1px" rounded="lg" p="4"><Flex className="delivery-history-heading" justify="space-between" align="center" gap="3"><Heading size="md">Delivery history</Heading>
 <RefreshButton onClick={()=>void load()} disabled={loading}/></Flex>{error&&<Text role="alert" color="fg.error">{error}</Text>}
 {loading?<Text role="status">Loading delivery history…</Text>:error?null:rows.length?<Stack gap="2" className="settings-log-list">{rows.map((r,i)=><Flex key={i} className="delivery-row" gap="3" align="center" wrap="wrap" borderWidth="1px" rounded="lg" p="3">
 <span className={"feature-symbol delivery-symbol "+(r.status==="delivered"||r.status==="success"?"success":"error")}><FeatureIcon name={r.status==="delivered"||r.status==="success"?"check":"alert"}/></span>
 <Box flex="1" minWidth="0" className="delivery-description"><Text fontWeight="semibold">{deliveryLabel(r.provider)} · {deliveryLabel(r.event)} event</Text><Text color="fg.muted" fontSize="sm">{displayTimestamp(new Date(r.ts*1000))} · {r.attempts} {r.attempts===1?"attempt":"attempts"}</Text></Box>
 <span className={"settings-log-badge "+(r.status==="delivered"||r.status==="success"?"success":r.status==="error"||r.status==="failed"?"error":"")}>{deliveryLabel(r.status)}</span>
 </Flex>)}</Stack>:<Text mt="3" color="fg.muted">No deliveries recorded.</Text>}
 {!loading&&!error&&total>0&&<Pagination size={size} page={page} total={total} onSize={n=>{setSize(n);setPage(0)}} onPage={setPage}/>}
 </Box>
}
type Config={enabled?:boolean;configured?:boolean;target?:string;url?:string;
 smtp_host?:string;smtp_port?:number;smtp_username?:string;smtp_from?:string};
const integrations={
 telegram:{name:"Telegram",guide:"https://core.telegram.org/bots/tutorial",help:"Create a bot with BotFather and enter its chat ID."},
 gotify:{name:"Gotify",guide:"https://gotify.net/docs/pushmsg",help:"Enter your Gotify server and application token."},
 discord:{name:"Discord",guide:"https://discord.com/developers/docs/resources/webhook",help:"Create a channel webhook and paste its URL as the secret."},
 slack:{name:"Slack",guide:"https://docs.slack.dev/messaging/sending-messages-using-incoming-webhooks/",help:"Create an incoming webhook and paste its URL as the secret."},
 teams:{name:"Microsoft Teams",guide:"https://learn.microsoft.com/en-us/microsoftteams/platform/webhooks-and-connectors/how-to/connectors-using",help:"Create a Teams Workflow webhook and paste its URL as the secret."},
 ntfy:{name:"ntfy",guide:"https://docs.ntfy.sh/publish/",help:"Enter a topic and optionally your self-hosted server and access token."},
 pushover:{name:"Pushover",guide:"https://pushover.net/api",help:"Enter your user or group key and application token."},
 email:{name:"Email (SMTP)",guide:"https://docs.python.org/3/library/smtplib.html",help:"Enter an authenticated SMTP server. TLS is required."},
 webhook:{name:"Signed webhook",guide:"https://docs.python.org/3/library/hmac.html",help:"Send signed JSON to a public HTTPS endpoint. Verify the timestamp and X-Cink-Signature with your signing secret."},
 sns:{name:"Amazon SNS",guide:"https://docs.aws.amazon.com/sns/latest/dg/sns-publishing.html",help:"Enter a topic ARN and AWS credentials with permission to publish to it."},
} as const;
type Provider=keyof typeof integrations;
export function Integration({provider,config,onSaved}:{provider:Provider;config:Config;onSaved:()=>void}) {
 const [confirmClear,setConfirmClear]=useState(false),[clearing,setClearing]=useState(false),[clearError,setClearError]=useState("");
 const info=integrations[provider];
 const privateTarget=provider==="ntfy"||provider==="pushover"||provider==="sns";
 const [enabled,setEnabled]=useState(!!config.enabled),[target,setTarget]=useState(privateTarget?"":config.target||""),
  [url,setUrl]=useState(config.url||""),[token,setToken]=useState("");
 const [host,setHost]=useState(config.smtp_host||""),[port,setPort]=useState(config.smtp_port||587),
  [username,setUsername]=useState(config.smtp_username||""),[from,setFrom]=useState(config.smtp_from||"");
 const [accessKey,setAccessKey]=useState("");
 useEffect(()=>{setEnabled(!!config.enabled);setTarget(privateTarget?"":config.target||"");setUrl(config.url||"");setToken("");
  setHost(config.smtp_host||"");setPort(config.smtp_port||587);setUsername(config.smtp_username||"");setFrom(config.smtp_from||"");setAccessKey("")},[config,privateTarget]);
 async function act(test:boolean) {
  try{await waitForOperation(()=>apiRequest("settings/notifications/"+provider+(test?"/test":""),test?"POST":"PUT",
   test?{}:{enabled,target,url,token,access_key:accessKey,smtp_host:host,smtp_port:port,smtp_username:username,smtp_from:from}));
   notify(test?"Test notification sent.":"Integration saved.");if(!test)onSaved()
  }catch(e){notify((e as Error).message,"error")}
 }
 async function clear() {
  setClearing(true);setClearError("");
  try{await waitForOperation(()=>apiRequest("settings/notifications/"+provider,"DELETE"));
   setConfirmClear(false);onSaved();notify("Integration configuration cleared.");
  }catch(e){setClearError((e as Error).message)}finally{setClearing(false)}
 }
 const targetLabel=provider==="telegram"?"Chat ID":provider==="ntfy"?"Topic":provider==="pushover"?"User or group key":provider==="sns"?"SNS topic ARN":"Recipient email";
 const hasTarget=["telegram","ntfy","pushover","email","sns"].includes(provider);
 const secretLabel=["discord","slack","teams"].includes(provider)?"Webhook URL":provider==="email"?"SMTP password":
  provider==="ntfy"?"Access token (optional)":provider==="webhook"?"Signing secret":provider==="sns"?"AWS secret access key":"Token";
 return <Box as="form" className="box notice-form" onSubmit={e=>{e.preventDefault();void act(false)}}><Stack gap="3">
 <Flex className="notification-provider-heading" justify="space-between" align="center" gap="3" wrap="wrap">
  <Flex align="center" gap="3" minWidth="0"><NotificationProviderIcon provider={provider}/><Heading size="md">{info.name}</Heading></Flex>
  <Text color="fg.muted" fontSize="sm">{config.configured?"Configured":"Not configured"}</Text>
 </Flex>
 <Text>{info.help} <a href={info.guide} target="_blank" rel="noopener noreferrer">Setup guide ↗</a></Text>
 <Switch checked={enabled} onChange={setEnabled}>Enable integration</Switch>
 {hasTarget&&(privateTarget
  ?<PasswordField label={targetLabel+(config.configured?" · leave blank to keep":"")} value={target} set={setTarget} required={false} autoComplete="new-password"/>
  :<label>{targetLabel}<Input value={target} onChange={e=>setTarget(e.target.value)}/></label>)}
 {(provider==="gotify"||provider==="ntfy")&&<label>Server URL{provider==="ntfy"?" (optional)":""}<Input type="url" value={url} onChange={e=>setUrl(e.target.value)} placeholder={provider==="ntfy"?"https://ntfy.sh":"https://gotify.example.com"}/></label>}
 {provider==="webhook"&&<label>HTTPS endpoint<Input type="url" value={url} onChange={e=>setUrl(e.target.value)}/></label>}
 {provider==="sns"&&<PasswordField label={config.configured?"AWS access key ID · leave blank to keep":"AWS access key ID"} value={accessKey} set={setAccessKey} required={false} autoComplete="new-password"/>}
 {provider==="email"&&<>
 <label>SMTP host<Input value={host} onChange={e=>setHost(e.target.value)}/></label>
 <label>SMTP port<Input type="number" min={1} max={65535} value={port} onChange={e=>setPort(Number(e.target.value))}/></label>
 <label>SMTP username<Input value={username} onChange={e=>setUsername(e.target.value)}/></label>
 <label>From address<Input type="email" value={from} onChange={e=>setFrom(e.target.value)}/></label></>}
 <PasswordField label={config.configured?"Secret · leave blank to keep":secretLabel} value={token} set={setToken} required={false} autoComplete="new-password"/>
 <Flex gap="2" wrap="wrap"><Button type="submit" className="primary">Save integration</Button><Button type="button" variant="outline" disabled={!config.configured} onClick={()=>void act(true)}>Send test</Button><Button type="button" variant="outline" disabled={!config.configured} onClick={()=>{setClearError("");setConfirmClear(true)}}>Clear integration</Button></Flex>
 {confirmClear&&<Modal title={"Clear "+info.name+" integration?"} onClose={()=>{if(!clearing)setConfirmClear(false)}}>
  <p>This removes the saved configuration and credentials and disables delivery through this integration.</p>
  {clearError&&<p role="alert">{clearError}</p>}
  <footer><button type="button" disabled={clearing} onClick={()=>setConfirmClear(false)}>Cancel</button><button type="button" className="bad" disabled={clearing} onClick={()=>void clear()}>{clearing?"Clearing…":"Clear integration"}</button></footer>
 </Modal>}
 </Stack></Box>;
}
export function NotificationControls({data,onSaved}:{data:{notifications?:Record<string,Config>;notification_types?:string[]};onSaved:()=>void}) {
 return <Stack className="notification-controls" gap="4"><Text className="info-note">Connect services and choose which sync events to send.</Text><Heading size="md">Integration configuration</Heading><Text className="info-note integration-help">Save each integration before sending a test message.</Text>
 {(Object.keys(integrations) as Provider[]).map(p=><Integration key={p} provider={p} config={data.notifications?.[p]||{}} onSaved={onSaved}/>)}
 <Heading size="md" className="notification-types-heading">Notification types</Heading><Text className="info-note events-help">Selected events are sent to every enabled integration.</Text>
 <Box className="notification-types-card" borderWidth="1px" rounded="lg" p="4"><NoticeTypes initial={data.notification_types||EMPTY_TYPES} onSaved={onSaved}/></Box><DeliveryHistory/></Stack>;
}
