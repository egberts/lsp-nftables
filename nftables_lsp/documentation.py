"""Reference text shared by keyword hover and completion."""

NFT_MANUAL = "https://netfilter.org/projects/nftables/manpage.html"

GET_ELEMENT_HELP = (
    "get element [family] <table> <set> { <element>[, ...] }",
    "Look up elements in a named set. For an interval set, return the interval containing the element.",
)
REPLACE_RULE_HELP = (
    "replace rule [family] <table> <chain> handle <id> <statement> …",
    "Replace the existing rule identified by its handle with the supplied statements.",
)

# Shared definitions for keywords that appear in several command productions.
KEYWORD_DESCRIPTIONS = {
    "accept": "Accept the packet or use accept as the default chain verdict.",
    "ah": "Authentication Header fields.",
    "arp": "Address Resolution Protocol. As a family, it covers ARP traffic.",
    "auto-merge": "Merge overlapping or adjacent elements of an interval set.",
    "bridge": "Address family for Ethernet bridge traffic.",
    "bytes": "Number of bytes recorded by a counter or used for a quota.",
    "cgroup": "Control group identifier associated with the packet socket.",
    "chain": "An ordered list of rules attached to a table.",
    "chains": "Chains in the selected scope.",
    "class": "Geneve option class.",
    "comment": "Attach a quoted description to the enclosing object.",
    "comp": "IP Payload Compression Protocol header fields.",
    "constant": "Keep set contents fixed while the set is bound to a rule.",
    "count": "Declare a named concurrent connection limit.",
    "counter": "A packet and byte counter.",
    "counters": "Named packet and byte counters in the selected scope.",
    "cpu": "Number of the CPU processing the packet.",
    "ct": "Connection tracking information or a named connection tracking object.",
    "day": "Current day of the week.",
    "data": "Payload of a Geneve option.",
    "dccp": "Datagram Congestion Control Protocol header fields.",
    "device": "Network device associated with a hook.",
    "devices": "Network devices associated with the chain or flowtable hook.",
    "direction": "Select the ingress or egress direction for ERSPAN metadata.",
    "dormant": "Deactivate the table by unregistering its base chains.",
    "dport": "Destination port for the tunnel or connection tracking expectation.",
    "drop": "Discard the packet.",
    "dst": "IPv6 Destination Options extension header.",
    "dynamic": "Allow updates to the set from the packet path.",
    "element": "An entry in a set or map.",
    "elements": "Initial entries for the set or map.",
    "erspan": "Configure Encapsulated Remote Switched Port Analyzer tunnel metadata.",
    "esp": "Encapsulating Security Payload header fields.",
    "ether": "Ethernet link-layer header fields.",
    "exthdr": "Test whether an IPv6 extension header is present.",
    "expectation": "Configure an expectation for a related connection.",
    "fib": "Look up routing information in the forwarding information base.",
    "flags": "Set options for the enclosing declaration.",
    "flow": "Part of the `flow table` or `flow tables` command syntax.",
    "flowtable": "A named flowtable for accelerating established packet flows.",
    "flowtables": "Named flowtables in the selected scope.",
    "frag": "IPv6 Fragment extension header fields.",
    "gbp": "Group Policy metadata for VXLAN.",
    "gc-interval": "Interval between garbage collection runs for expired entries.",
    "geneve": "Geneve encapsulation header fields.",
    "gre": "Generic Routing Encapsulation header fields.",
    "gretap": "GRE TAP encapsulation for Ethernet frames.",
    "handle": "Numeric identifier assigned to an nftables object or rule.",
    "hbh": "IPv6 Hop-by-Hop Options extension header.",
    "helper": "Configure a connection tracking helper for an application protocol.",
    "hook": "Netfilter hook where the base chain or flowtable is registered.",
    "hooks": "Registered Netfilter hooks and their priorities.",
    "hour": "Current time of day.",
    "ibrname": "Name of the input bridge interface.",
    "ibriport": "Scanner alias for `ibrname`, the input bridge interface name.",
    "icmp": "Internet Control Message Protocol fields for IPv4.",
    "icmpv6": "Internet Control Message Protocol fields for IPv6.",
    "igmp": "Internet Group Management Protocol header fields.",
    "id": "Numeric tunnel identifier or ERSPAN hardware ID, depending on the block.",
    "iif": "Input interface index.",
    "iifgroup": "Group of the input interface.",
    "iifname": "Name of the input interface.",
    "iiftype": "Hardware type of the input interface.",
    "inet": "Address family that handles IPv4 and IPv6 in one table.",
    "index": "Index stored in ERSPAN metadata.",
    "interval": "Allow a set or map to store ranges of keys.",
    "ip": "IPv4 address family or IPv4 header fields, depending on context.",
    "ip6": "IPv6 address family or IPv6 header fields, depending on context.",
    "ipsec": "IPsec tunnel or security association information.",
    "jhash": "Compute a Jenkins hash from an expression.",
    "json": "Use the JSON representation of a ruleset or event stream.",
    "l3proto": "Layer 3 address family for a connection tracking object.",
    "limit": "A rate limit for packets or bytes.",
    "limits": "Named rate limits in the selected scope.",
    "map": "A collection that associates keys with values or verdicts.",
    "maps": "Named maps in the selected scope.",
    "mark": "The packet mark, a value carried in packet metadata.",
    "maxseg": "Scanner alias for the TCP SYN proxy maximum segment size (`mss`).",
    "meta": "Access packet metadata such as interface, length, or mark.",
    "meter": "A meter tracks state separately for each key, such as a source address.",
    "meters": "Meters in the selected scope.",
    "mh": "IPv6 Mobility Header fields.",
    "mss": "Maximum TCP segment size advertised by the SYN proxy.",
    "netdev": "Address family for packet processing at device ingress or egress.",
    "nftrace": "Packet metadata that enables or reports nftables tracing.",
    "numgen": "Generate incremental or random numbers over a configured range.",
    "obrname": "Name of the output bridge interface.",
    "obriport": "Scanner alias for `obrname`, the output bridge interface name.",
    "oif": "Output interface index.",
    "oifgroup": "Group of the output interface.",
    "oifname": "Name of the output interface.",
    "oiftype": "Hardware type of the output interface.",
    "offload": "Request hardware offload for the chain or flowtable.",
    "opttype": "Geneve option type.",
    "osf": "Passive operating-system fingerprinting for TCP packets.",
    "over": "Select usage above a quota or connection count threshold.",
    "owner": "Restrict changes to the process that owns the table.",
    "packets": "Initialize a counter with a packet count.",
    "persist": "Keep an owner table after the owning process exits.",
    "pkttype": "Packet type, such as unicast, broadcast, or multicast.",
    "policy": "Default verdict for a base chain if packet evaluation reaches its end.",
    "priority": "Controls evaluation order among chains or flowtables on the same hook.",
    "protocol": "Transport protocol used by the connection tracking object.",
    "quota": "A traffic quota that tracks bytes against a configured threshold.",
    "quotas": "Named traffic quotas in the selected scope.",
    "rate": "Packet or byte rate for a named limit.",
    "rt": "Routing information associated with a packet, such as its next hop.",
    "rt0": "IPv6 type 0 Routing Header fields.",
    "rt2": "IPv6 type 2 Routing Header fields.",
    "rtclassid": "Routing realm associated with the packet.",
    "rule": "A sequence of matches and actions evaluated in a chain.",
    "rules": "Rules in the selected scope.",
    "ruleset": "The collection of nftables tables and the objects they contain.",
    "sack-perm": "Advertise TCP selective acknowledgment support in the SYN proxy.",
    "sctp": "Stream Control Transmission Protocol header fields.",
    "secmark": "A named security mark object that carries a security context.",
    "secmarks": "Named security mark objects in the selected scope.",
    "set": "A collection of keys used for membership tests.",
    "sets": "Named sets in the selected scope.",
    "size": "Maximum number of entries for the set, map, or expectation object.",
    "skgid": "Group ID associated with the originating socket.",
    "skuid": "User ID associated with the originating socket.",
    "socket": "Look up attributes of a socket associated with the packet.",
    "sport": "Source port for the tunnel's outer transport header.",
    "srh": "IPv6 Segment Routing Header fields.",
    "symhash": "Compute a symmetric flow hash with the same result in both directions.",
    "synproxy": "An object that proxies TCP SYN handshakes.",
    "synproxys": "Named SYN proxy objects in the selected scope.",
    "table": "A container for chains, sets, and other objects in one address family.",
    "tables": "Tables in the selected scope.",
    "tcp": "Transmission Control Protocol header fields.",
    "th": "Transport header fields such as source and destination ports.",
    "time": "Current date and time.",
    "timeout": "Lifetime of an entry or a connection tracking object, depending on context.",
    "timestamp": "Advertise TCP timestamp support in the SYN proxy.",
    "tos": "Type of service for the outer tunnel header.",
    "ttl": "Time to live for the outer tunnel header.",
    "tunnel": "A named tunnel object or an expression that accesses tunnel metadata.",
    "tunnels": "Named tunnel objects in the selected scope.",
    "type": "Select the data type or kind of the enclosing declaration.",
    "typeof": "Derive a set or map data type from an nftables expression.",
    "udp": "User Datagram Protocol header fields.",
    "udplite": "UDP-Lite header fields.",
    "until": "Select usage up to the quota or connection count threshold.",
    "version": "ERSPAN header version.",
    "vlan": "IEEE 802.1Q VLAN header fields.",
    "vm": "The first keyword of `vm json`, which selects JSON format.",
    "vxlan": "Virtual Extensible LAN encapsulation header fields.",
    "wscale": "TCP window scale advertised by the SYN proxy.",
    "xml": "The grammar recognizes XML format, which nft marks unsupported.",
}

KEYWORD_HELP = {
    ("input", "add"): ("add <object> …", "Add an object or rule to the ruleset."),
    ("input", "create"): ("create <object> …", "Create a ruleset object and fail if it already exists."),
    ("input", "define"): ("define <name> = <expression>", "Define a variable for use in the ruleset."),
    ("input", "delete"): ("delete <object> …", "Remove an object or rule from the ruleset."),
    ("input", "describe"): ("describe <expression>", "Display the data type and properties of an expression."),
    ("input", "destroy"): ("destroy <object> …", "Remove a ruleset object if it exists."),
    ("input", "export"): ("export [ruleset] <format>", "Serialize the ruleset in the requested format."),
    ("input", "flush"): ("flush <object> …", "Clear the contents of the selected ruleset object."),
    ("input", "get"): GET_ELEMENT_HELP,
    ("input", "import"): ("import [ruleset] <format>", "Import a ruleset in the requested format."),
    ("input", "include"): ('include "<path>"', "Read additional configuration from the specified file or glob."),
    ("input", "insert"): ("insert rule …", "Insert a rule at the beginning of a chain or before a specified rule."),
    ("input", "list"): ("list <object> …", "Display nftables objects or rules."),
    ("input", "monitor"): (
        "monitor [new | destroy] [<object>] [<format>]",
        "Listen for ruleset events. Use `monitor trace` for packet traces.",
    ),
    ("input", "redefine"): ("redefine <name> = <expression>", "Change the definition of a variable."),
    ("input", "rename"): ("rename chain [family] <table> <chain> <new-name>", "Change the name of a chain."),
    ("input", "replace"): REPLACE_RULE_HELP,
    ("input", "reset"): ("reset <object> …", "Reset state such as counters or quota usage."),
    ("input", "table"): (
        "table [family] <name> { … }", "Declare a table that contains chains, sets, and other objects.",
    ),
    ("input", "undefine"): ("undefine <name>", "Remove a variable definition."),
    ("add_cmd", "table"): (
        "add table [family] <name> [ { … } ]",
        "Add a table with the given name and address family.",
    ),
    ("table_block", "ct"): (
        "ct { helper | timeout | expectation | count } <name> { … }",
        "Declare a named connection tracking object inside the table.",
    ),
    ("table_block", "flags"): (
        "flags <flag>[, <flag> …]", "Set table flags such as dormant, owner, or persist.",
    ),
    ("table_block", "comment"): ("comment \"<text>\"", "Attach a description to the table."),
    ("ct_timeout_block", "policy"): (
        "policy = { <state>: <timeout>[, …] }", "Set connection tracking timeouts by protocol state.",
    ),
    ("set_block", "policy"): ("policy { performance | memory }", "Choose a set implementation preference."),
    ("map_block", "policy"): ("policy { performance | memory }", "Choose a map implementation preference."),
    ("set_flag", "timeout"): ("flags timeout", "Allow elements in the set or map to expire."),
    ("create_cmd", "table"): (
        "create table [family] <name>", "Create a table and fail if it already exists.",
    ),
    ("flush_cmd", "table"): (
        "flush table [family] <name>", "Remove the rules in all chains of the named table.",
    ),
    ("insert_cmd", "rule"): (
        "insert rule [family] <table> <chain> [handle <id> | index <index>] <statement> …",
        "Insert a rule at the start of the chain or before the specified rule.",
    ),
    ("rename_cmd", "chain"): (
        "rename chain [family] <table> <chain> <new-name>", "Change the name of a chain.",
    ),
    ("replace_cmd", "rule"): REPLACE_RULE_HELP,
    ("delete_cmd", "table"): (
        "delete table [family] <name>",
        "Delete the named table in the specified address family.",
    ),
    ("destroy_cmd", "table"): (
        "destroy table [family] { <table> | handle <id> }",
        "Remove an existing table by name or handle.",
    ),
    ("destroy_cmd", "chain"): (
        "destroy chain [family] <table> { <chain> | handle <id> }",
        "Remove a chain if it exists. The chain must be empty and unreferenced.",
    ),
    ("destroy_cmd", "rule"): (
        "destroy rule [family] <table> <chain> handle <id>",
        "Remove a rule by its handle if it exists.",
    ),
    ("destroy_cmd", "set"): (
        "destroy set [family] <table> { <set> | handle <id> }",
        "Remove a named set if it exists.",
    ),
    ("destroy_cmd", "map"): (
        "destroy map [family] <table> <map>",
        "Remove a map by name if it exists.",
    ),
    ("destroy_cmd", "element"): (
        "destroy element [family] <table> <set-or-map> { <element>[, ...] }",
        "Remove the specified elements that exist in a named set or map.",
    ),
    ("destroy_cmd", "flowtable"): (
        "destroy flowtable [family] <table> { <flowtable> | handle <id> }",
        "Remove a packet flow offload table if it exists.",
    ),
    ("destroy_cmd", "counter"): (
        "destroy counter [family] <table> { <name> | handle <id> }",
        "Remove a named packet and byte counter if it exists.",
    ),
    ("destroy_cmd", "quota"): (
        "destroy quota [family] <table> { <name> | handle <id> }",
        "Remove a named traffic quota if it exists.",
    ),
    ("destroy_cmd", "ct"): (
        "destroy ct { helper | timeout | expectation } [family] <table> <name>\n"
        "destroy ct count [family] <table> { <name> | handle <id> }",
        "Remove a connection tracking helper, timeout, expectation, or connection limit if it exists.",
    ),
    ("destroy_cmd", "limit"): (
        "destroy limit [family] <table> { <name> | handle <id> }",
        "Remove a named rate limit if it exists.",
    ),
    ("destroy_cmd", "secmark"): (
        "destroy secmark [family] <table> { <name> | handle <id> }",
        "Remove a named security mark object if it exists.",
    ),
    ("destroy_cmd", "synproxy"): (
        "destroy synproxy [family] <table> { <name> | handle <id> }",
        "Remove a named TCP SYN proxy object if it exists.",
    ),
    ("destroy_cmd", "tunnel"): (
        "destroy tunnel [family] <table> { <name> | handle <id> }",
        "Remove a named tunnel object if it exists.",
    ),
    ("get_cmd", "element"): GET_ELEMENT_HELP,
    ("list_cmd", "table"): (
        "list table [family] <name>",
        "Display the chains and rules in the named table.",
    ),
    ("list_cmd", "tables"): (
        "list tables [family]",
        "List all nftables tables. Supply an address family to restrict the list to that family.",
    ),
    ("monitor_cmd", "new"): (
        "monitor new [<object>] [<format>]", "Show creation events.",
    ),
    ("monitor_cmd", "destroy"): (
        "monitor destroy [<object>] [<format>]", "Show removal events.",
    ),
    ("monitor_cmd", "tables"): (
        "monitor [new | destroy] tables [<format>]", "Show events for tables.",
    ),
    ("monitor_cmd", "chains"): (
        "monitor [new | destroy] chains [<format>]", "Show events for chains.",
    ),
    ("monitor_cmd", "sets"): (
        "monitor [new | destroy] sets [<format>]", "Show events for sets.",
    ),
    ("monitor_cmd", "rules"): (
        "monitor [new | destroy] rules [<format>]", "Show events for rules.",
    ),
    ("monitor_cmd", "elements"): (
        "monitor [new | destroy] elements [<format>]", "Show events for set elements.",
    ),
    ("monitor_cmd", "ruleset"): (
        "monitor [new | destroy] ruleset [<format>]", "Show ruleset changes across object types.",
    ),
    ("monitor_cmd", "trace"): (
        "monitor trace", "Show trace events for packets with nftrace enabled.",
    ),
    ("monitor_cmd", "json"): (
        "monitor [new | destroy] [<object>] json", "Print events in JSON format.",
    ),
    ("monitor_cmd", "vm"): (
        "monitor [new | destroy] [<object>] vm json", "Select JSON output using the two-keyword format.",
    ),
    ("monitor_cmd", "xml"): (
        "monitor [new | destroy] [<object>] xml", "The grammar recognizes XML output, which nft marks unsupported.",
    ),
}


def preferred_markup(formats: list[str]) -> str:
    return next((kind for kind in formats if kind in {"markdown", "plaintext"}), "plaintext")


def keyword_help(production: str | None, word: str, kind: str) -> dict[str, str] | None:
    entry = KEYWORD_HELP.get((production, word))
    if entry is None and production is not None and not production.endswith("_cmd"):
        entry = KEYWORD_HELP.get(("input", word))
    if entry is None:
        description = KEYWORD_DESCRIPTIONS.get(word)
        if description is None:
            return None
        syntax = word
        if production == "family_spec_explicit":
            syntax = f"add table {word} <name>"
        if production is not None and production.endswith("_cmd"):
            verb = production.removesuffix("_cmd")
            target = "vm json" if word == "vm" else word
            syntax = f"{verb} {target} …"
            command = KEYWORD_HELP.get(("input", verb))
            if command is not None:
                description = f"{command[1]}\n\n{description}"
    else:
        syntax, description = entry
    if kind == "markdown":
        commands = "\n\n".join(f"`{line}`" for line in syntax.splitlines())
        value = f"{commands}\n\n{description}\n\n[nftables manual]({NFT_MANUAL})"
    else:
        value = f"{syntax}\n\n{description}\n\nnftables manual ({NFT_MANUAL})"
    return {"kind": kind, "value": value}
