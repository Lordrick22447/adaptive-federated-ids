/** Plain-language names and descriptions for the 15 CICIDS2017 classes. */
export const BENIGN = 'BENIGN';

export const ATTACKS = {
  DDoS: { name: 'DDoS flood', what: 'Many machines flood one server until real users cannot get in.', action: 'Rate-limit or block the sending addresses upstream, and turn on DDoS protection.' },
  'DoS Hulk': { name: 'DoS Hulk', what: 'One machine floods a web server with requests that look different each time.', action: 'Rate-limit requests per address at the web server or firewall.' },
  'DoS GoldenEye': { name: 'DoS GoldenEye', what: 'Holds many web connections open to use up the server.', action: 'Cap connections per address and shorten keep-alive time.' },
  'DoS slowloris': { name: 'Slowloris', what: 'Sends web requests very slowly so the server runs out of connections.', action: 'Set a short timeout for incomplete request headers.' },
  'DoS Slowhttptest': { name: 'Slow HTTP', what: 'Keeps web requests half finished to tie up the server.', action: 'Set a minimum data rate and a timeout for request bodies.' },
  PortScan: { name: 'Port scan', what: 'Knocks on many ports to find a way in. Often the first step of an attack.', action: 'Block the scanning address and check which ports answered.' },
  'SSH-Patator': { name: 'SSH password guessing', what: 'Tries password after password on a remote login.', action: 'Lock out the address, and use keys instead of passwords.' },
  'FTP-Patator': { name: 'FTP password guessing', what: 'Tries password after password on a file server.', action: 'Lock out the address, and switch from FTP to SFTP.' },
  Bot: { name: 'Botnet traffic', what: 'An infected machine talking to whoever controls it.', action: 'Isolate the machine and check it for malware.' },
  'Web Attack - XSS': { name: 'Web attack: XSS', what: 'Tries to plant a script in a web page that other people will open.', action: 'Check the page for unescaped input and review the web server log.' },
  'Web Attack - Brute Force': { name: 'Web attack: password guessing', what: 'Tries many passwords on a website login form.', action: 'Limit login attempts and require a second factor.' },
  'Web Attack - Sql Injection': { name: 'Web attack: SQL injection', what: 'Hides database commands inside a web form.', action: 'Use parameterised queries and review the database log.' },
  Infiltration: { name: 'Infiltration', what: 'A machine inside the network has been taken over and explores it.', action: 'Isolate the machine and look for movement to others.' },
  Heartbleed: { name: 'Heartbleed', what: 'Exploits an old OpenSSL bug to read a server\'s memory.', action: 'Patch OpenSSL and replace its certificates and passwords.' },
};

export const label = (cls) => (cls === BENIGN ? 'Normal' : ATTACKS[cls]?.name ?? cls);

/** How a verdict compares with the recorded truth. */
export function outcome(flow) {
  const flagged = flow.verdict !== BENIGN;
  if (!flow.actual) return flagged ? 'flagged' : 'normal';
  const attack = flow.actual !== BENIGN;
  if (attack) return flagged ? 'caught' : 'missed';
  return flagged ? 'false-alarm' : 'normal';
}
