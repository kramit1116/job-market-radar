# ruff: noqa: E501
"""Place names used to tell "the same role in another place" from "another role". Lower case, single tokens or phrases.
A stand-in for GeoNames (CC BY 4.0): it lists countries, US states and the larger cities seen in postings. A place missing here makes two
postings of one role look like two roles, which lowers duplicate recall; it never merges different roles."""

COUNTRIES = (
    "afghanistan albania algeria argentina armenia australia austria azerbaijan bahrain bangladesh belarus belgium bolivia bosnia brazil bulgaria cambodia cameroon canada chile china "
    "colombia croatia cyprus czechia czech denmark ecuador egypt estonia ethiopia finland france georgia germany ghana greece guatemala hungary iceland india indonesia iran iraq ireland "
    "israel italy jamaica japan jordan kazakhstan kenya korea kuwait latvia lebanon lithuania luxembourg malaysia malta mexico moldova morocco myanmar nepal netherlands nigeria norway "
    "oman pakistan panama paraguay peru philippines poland portugal qatar romania russia rwanda senegal serbia singapore slovakia slovenia spain sweden switzerland taiwan tanzania thailand "
    "tunisia turkey turkiye uganda ukraine uruguay uzbekistan venezuela vietnam zimbabwe england scotland wales"
).split()
US_STATES = (
    "alabama alaska arizona arkansas california colorado connecticut delaware florida hawaii idaho illinois indiana iowa kansas kentucky louisiana maine maryland massachusetts michigan "
    "minnesota mississippi missouri montana nebraska nevada hampshire jersey mexico carolina dakota ohio oklahoma oregon pennsylvania tennessee texas utah vermont virginia wisconsin wyoming"
).split()
CITIES = (
    "atlanta austin baltimore boston boulder charlotte chicago cincinnati cleveland columbus dallas denver detroit houston indianapolis irvine miami minneapolis nashville newark orlando "
    "philadelphia phoenix pittsburgh portland raleigh richmond sacramento seattle tampa tysons arlington laurel norfolk reston bellevue sunnyvale oakland jose diego "
    "toronto vancouver montreal ottawa calgary london manchester edinburgh bristol belfast cambridge leeds berlin munich hamburg frankfurt cologne stuttgart paris lyon madrid barcelona lisbon porto "
    "amsterdam rotterdam brussels dublin cork warsaw krakow prague budapest vienna zurich geneva stockholm gothenburg oslo copenhagen helsinki tallinn riga vilnius athens istanbul milan rome "
    "bangalore bengaluru mumbai delhi gurugram gurgaon hyderabad pune chennai kolkata noida singapore tokyo osaka seoul beijing shanghai shenzhen taipei manila jakarta bangkok hanoi kuala lumpur "
    "sydney melbourne brisbane perth auckland wellington dubai abu dhabi riyadh doha cairo lagos nairobi johannesburg cape town tel aviv jerusalem haifa sao paulo rio janeiro buenos aires "
    "santiago bogota lima mexico city guadalajara monterrey medellin"
).split()
ALL = frozenset(COUNTRIES) | frozenset(US_STATES) | frozenset(CITIES)
