"""City names for airports, and which cities need the airport spelled out."""
import re

# Cities with more than one airline airport. On its own the name would leave
# you guessing, so the route shows the code too: New York (JFK).
SHARED = {
    "New York": "JFK LGA", "Chicago": "ORD MDW", "Washington": "IAD DCA", "Houston": "IAH HOU",
    "Dallas": "DFW DAL", "Orlando": "MCO SFB", "Toronto": "YYZ YTZ", "Mexico City": "MEX NLU",
    "S\u00e3o Paulo": "GRU CGH VCP", "Rio de Janeiro": "GIG SDU", "Buenos Aires": "EZE AEP",
    "San Juan": "SJU SIG", "London": "LHR LGW STN LTN LCY SEN", "Paris": "CDG ORY BVA",
    "Milan": "MXP LIN BGY", "Rome": "FCO CIA", "Stockholm": "ARN BMA NYO", "Moscow": "SVO DME VKO",
    "Istanbul": "IST SAW", "Dubai": "DXB DWC", "Tokyo": "HND NRT", "Osaka": "KIX ITM",
    "Seoul": "ICN GMP", "Beijing": "PEK PKX", "Shanghai": "PVG SHA", "Taipei": "TPE TSA",
    "Bangkok": "BKK DMK", "Jakarta": "CGK HLP", "Melbourne": "MEL AVV",
}
CITY = {code: city for city, codes in SHARED.items() for code in codes.split()}
# The data has no city for these, or an unhelpful one.
FIXED = {"PBI": "West Palm Beach", "RFD": "Rockford", "TTN": "Trenton"}


def city(code, given):
    """A plain city name: "Oslo (Gardermoen)" and "Providence/Warwick" lose
    the part after the name."""
    plain = re.split(r"[(/,]", given or "")[0].strip()
    return CITY.get(code) or FIXED.get(code) or plain or code


def with_code(name, code):
    """The name, plus the airport's code if its city has several."""
    return "%s (%s)" % (name, code) if code in CITY else name
