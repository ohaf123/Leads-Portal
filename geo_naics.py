NAICS_SECTORS = {
    "1. Healthcare & Senior Care (62)": (
        "Home Health Care Services", "Visiting Nurse", "Clinical Care",
        "In-Home Senior Care", "Home Care Caregivers", "Assisted Living Memory Care",
        "Mental Health Practice", "Behavioral Health Clinic", "Counseling Center",
        "Outpatient Specialty Clinic", "Urgent Care Walk-In Clinic", "Hospice Palliative Care",
        "Medical Staffing Nurse Registry", "Physical Therapy Chiropractic Rehab",
        "Dental Practice Orthodontics", "Med Spa Aesthetic Clinic", "Optometry Vision Care", "Veterinary Animal Hospital"
    ),
    "2. Coaching & Personal Development": (
        "Executive Leadership Coach", "Business Sales Coach", "Career Interview Coach",
        "Health Fitness Nutrition Coach", "Online Personal Trainer", "Life Mindset Coach",
        "Relationship Dating Coach", "Financial Wealth Mindset Coach"
    ),
    "3. Consulting & B2B Agencies (54)": (
        "Management Strategy Consulting", "Marketing Brand Growth Consulting",
        "Digital Marketing SEO Agency", "IT Cybersecurity Cloud Consulting",
        "AI Automation Workflow Agency", "HR Talent Recruiting Staffing Agency",
        "Healthcare Compliance Consulting", "Accounting Bookkeeping CPA Fractional CFO",
        "Law Firm Legal Practice", "Insurance Agency Brokerage"
    ),
    "4. Course Sellers & Online Education (61)": (
        "Online Course Creator Kajabi Teachable", "Cohort Bootcamp Training Program",
        "Paid Community Skool Circle Membership", "B2B Corporate Training Certification",
        "Digital Templates Playbooks Info Product"
    ),
    "5. Home Services, Trades & Contractors (23/56)": (
        "Roofing Contractor Storm Restoration", "Plumbing Heating Air Conditioning HVAC",
        "Electrical Contractor EV Charger", "Residential Commercial Cleaning Janitorial",
        "Landscaping Lawn Care Tree Service", "Pest Control Exterminators",
        "Painting Wall Covering Contractor", "General Contractor Home Remodeling",
        "Flooring Carpet Tile Epoxy", "Solar Energy Insulation Contractor",
        "Locksmith Security CCTV", "Junk Removal Moving Hauling",
        "Window Siding Garage Door Repair", "Pool Cleaning Maintenance"
    ),
    "6. Real Estate, Auto & Logistics (53/81/48)": (
        "Real Estate Brokerage Realtor", "Property Management HOA",
        "Mortgage Broker Home Lender", "Wealth Management Financial Advisor",
        "Auto Repair Mechanic Transmission", "Auto Body Collision Detailing Ceramic",
        "Car Dealership Used Auto", "Towing Roadside Assistance",
        "Freight Trucking Courier Last Mile Delivery"
    ),
    "7. Hospitality, Fitness & Retail (72/44/45)": (
        "Restaurant Cafe Bakery", "Catering Event Wedding Venue",
        "Hair Salon Barbershop Nail Studio", "Gym Fitness Studio Yoga CrossFit",
        "Hotel Boutique Vacation Rental", "E-Commerce Direct to Consumer Brand",
        "Boutique Specialty Retail Store", "Grocery Independent Pharmacy"
    )
}

US_STATES_MAP = {
    "alabama": "AL", "alaska": "AK", "arizona": "AZ", "arkansas": "AR", "california": "CA",
    "colorado": "CO", "connecticut": "CT", "delaware": "DE", "florida": "FL", "georgia": "GA",
    "hawaii": "HI", "idaho": "ID", "illinois": "IL", "indiana": "IN", "iowa": "IA",
    "kansas": "KS", "kentucky": "KY", "louisiana": "LA", "maine": "ME", "maryland": "MD",
    "massachusetts": "MA", "michigan": "MI", "minnesota": "MN", "mississippi": "MS", "missouri": "MO",
    "montana": "MT", "nebraska": "NE", "nevada": "NV", "new hampshire": "NH", "new jersey": "NJ",
    "new mexico": "NM", "new york": "NY", "north carolina": "NC", "north dakota": "ND", "ohio": "OH",
    "oklahoma": "OK", "oregon": "OR", "pennsylvania": "PA", "rhode island": "RI", "south carolina": "SC",
    "south dakota": "SD", "tennessee": "TN", "texas": "TX", "utah": "UT", "vermont": "VT",
    "virginia": "VA", "washington": "WA", "west virginia": "WV", "wisconsin": "WI", "wyoming": "WY",
    "district of columbia": "DC"
}

USA_STATE_HUBS = {
    "alabama": ["Birmingham, AL", "Huntsville, AL", "Mobile, AL", "Montgomery, AL", "Tuscaloosa, AL"],
    "alaska": ["Anchorage, AK", "Fairbanks, AK", "Juneau, AK"],
    "arizona": ["Phoenix, AZ", "Tucson, AZ", "Mesa, AZ", "Chandler, AZ", "Scottsdale, AZ", "Gilbert, AZ", "Tempe, AZ"],
    "arkansas": ["Little Rock, AR", "Fayetteville, AR", "Fort Smith, AR", "Springdale, AR", "Bentonville, AR"],
    "california": [
        "Los Angeles, CA", "San Diego, CA", "San Jose, CA", "San Francisco, CA", "Fresno, CA",
        "Sacramento, CA", "Long Beach, CA", "Oakland, CA", "Bakersfield, CA", "Anaheim, CA",
        "Santa Ana, CA", "Riverside, CA", "Irvine, CA", "Pasadena, CA", "Beverly Hills, CA"
    ],
    "colorado": ["Denver, CO", "Colorado Springs, CO", "Aurora, CO", "Fort Collins, CO", "Boulder, CO", "Lakewood, CO"],
    "connecticut": ["Bridgeport, CT", "Stamford, CT", "New Haven, CT", "Hartford, CT", "Waterbury, CT"],
    "delaware": ["Wilmington, DE", "Dover, DE", "Newark, DE"],
    "florida": [
        "Jacksonville, FL", "Miami, FL", "Tampa, FL", "Orlando, FL", "St. Petersburg, FL",
        "Fort Lauderdale, FL", "Tallahassee, FL", "Cape Coral, FL", "West Palm Beach, FL",
        "Boca Raton, FL", "Sarasota, FL", "Naples, FL"
    ],
    "georgia": ["Atlanta, GA", "Augusta, GA", "Columbus, GA", "Macon, GA", "Savannah, GA", "Alpharetta, GA", "Marietta, GA"],
    "hawaii": ["Honolulu, HI", "Pearl City, HI", "Hilo, HI", "Kailua, HI"],
    "idaho": ["Boise, ID", "Meridian, ID", "Nampa, ID", "Idaho Falls, ID"],
    "illinois": ["Chicago, IL", "Aurora, IL", "Naperville, IL", "Joliet, IL", "Rockford, IL", "Schaumburg, IL", "Evanston, IL"],
    "indiana": ["Indianapolis, IN", "Fort Wayne, IN", "Evansville, IN", "South Bend, IN", "Carmel, IN"],
    "iowa": ["Des Moines, IA", "Cedar Rapids, IA", "Davenport, IA", "Sioux City, IA"],
    "kansas": ["Wichita, KS", "Overland Park, KS", "Kansas City, KS", "Olathe, KS", "Topeka, KS"],
    "kentucky": ["Louisville, KY", "Lexington, KY", "Bowling Green, KY", "Covington, KY"],
    "louisiana": ["New Orleans, LA", "Baton Rouge, LA", "Shreveport, LA", "Lafayette, LA"],
    "maine": ["Portland, ME", "Lewiston, ME", "Bangor, ME"],
    "maryland": ["Baltimore, MD", "Columbia, MD", "Germantown, MD", "Silver Spring, MD", "Bethesda, MD", "Rockville, MD"],
    "massachusetts": ["Boston, MA", "Worcester, MA", "Springfield, MA", "Cambridge, MA", "Lowell, MA", "Quincy, MA"],
    "michigan": ["Detroit, MI", "Grand Rapids, MI", "Warren, MI", "Sterling Heights, MI", "Ann Arbor, MI", "Troy, MI"],
    "minnesota": ["Minneapolis, MN", "St. Paul, MN", "Rochester, MN", "Bloomington, MN", "Duluth, MN"],
    "mississippi": ["Jackson, MS", "Gulfport, MS", "Southaven, MS", "Hattiesburg, MS"],
    "missouri": ["Kansas City, MO", "St. Louis, MO", "Springfield, MO", "Columbia, MO", "Independence, MO"],
    "montana": ["Billings, MT", "Missoula, MT", "Great Falls, MT", "Bozeman, MT"],
    "nebraska": ["Omaha, NE", "Lincoln, NE", "Bellevue, NE"],
    "nevada": ["Las Vegas, NV", "Henderson, NV", "Reno, NV", "North Las Vegas, NV"],
    "new hampshire": ["Manchester, NH", "Nashua, NH", "Concord, NH"],
    "new jersey": ["Newark, NJ", "Jersey City, NJ", "Paterson, NJ", "Elizabeth, NJ", "Edison, NJ", "Hoboken, NJ", "Princeton, NJ"],
    "new mexico": ["Albuquerque, NM", "Las Cruces, NM", "Rio Rancho, NM", "Santa Fe, NM"],
    "new york": [
        "New York, NY", "Brooklyn, NY", "Queens, NY", "Manhattan, NY", "Buffalo, NY",
        "Rochester, NY", "Yonkers, NY", "Syracuse, NY", "Albany, NY", "White Plains, NY"
    ],
    "north carolina": ["Charlotte, NC", "Raleigh, NC", "Greensboro, NC", "Durham, NC", "Winston-Salem, NC", "Fayetteville, NC", "Cary, NC"],
    "north dakota": ["Fargo, ND", "Bismarck, ND", "Grand Forks, ND"],
    "ohio": ["Columbus, OH", "Cleveland, OH", "Cincinnati, OH", "Toledo, OH", "Akron, OH", "Dayton, OH"],
    "oklahoma": ["Oklahoma City, OK", "Tulsa, OK", "Norman, OK", "Broken Arrow, OK"],
    "oregon": ["Portland, OR", "Salem, OR", "Eugene, OR", "Gresham, OR", "Beaverton, OR", "Bend, OR"],
    "pennsylvania": ["Philadelphia, PA", "Pittsburgh, PA", "Allentown, PA", "Erie, PA", "Reading, PA", "King of Prussia, PA"],
    "rhode island": ["Providence, RI", "Warwick, RI", "Cranston, RI"],
    "south carolina": ["Charleston, SC", "Columbia, SC", "North Charleston, SC", "Greenville, SC", "Myrtle Beach, SC"],
    "south dakota": ["Sioux Falls, SD", "Rapid City, SD"],
    "tennessee": ["Nashville, TN", "Memphis, TN", "Knoxville, TN", "Chattanooga, TN", "Franklin, TN"],
    "texas": [
        "Houston, TX", "San Antonio, TX", "Dallas, TX", "Austin, TX", "Fort Worth, TX",
        "El Paso, TX", "Arlington, TX", "Plano, TX", "Irving, TX", "Frisco, TX", "McKinney, TX", "The Woodlands, TX"
    ],
    "utah": ["Salt Lake City, UT", "West Valley City, UT", "Provo, UT", "Orem, UT", "Sandy, UT", "Lehi, UT"],
    "vermont": ["Burlington, VT", "South Burlington, VT"],
    "virginia": ["Virginia Beach, VA", "Norfolk, VA", "Chesapeake, VA", "Richmond, VA", "Arlington, VA", "Alexandria, VA", "Tysons, VA"],
    "washington": ["Seattle, WA", "Spokane, WA", "Tacoma, WA", "Vancouver, WA", "Bellevue, WA", "Redmond, WA"],
    "west virginia": ["Charleston, WV", "Huntington, WV", "Morgantown, WV"],
    "wisconsin": ["Milwaukee, WI", "Madison, WI", "Green Bay, WI", "Kenosha, WI"],
    "wyoming": ["Cheyenne, WY", "Casper, WY"],
    "district of columbia": ["Washington, DC"]
}

 DEFAULT_TOP_HUBS = [
    "New York, NY", "Los Angeles, CA", "Chicago, IL", "Houston, TX", "Phoenix, AZ",
    "Philadelphia, PA", "San Antonio, TX", "San Diego, CA", "Dallas, TX", "Austin, TX",
    "Jacksonville, FL", "Fort Worth, TX", "Columbus, OH", "Charlotte, NC", "San Francisco, CA",
    "Indianapolis, IN", "Seattle, WA", "Denver, CO", "Washington, DC", "Boston, MA",
    "Nashville, TN", "Detroit, MI", "Portland, OR", "Las Vegas, NV", "Miami, FL",
    "Atlanta, GA", "Minneapolis, MN", "Tampa, FL", "Orlando, FL", "Raleigh, NC"
]
