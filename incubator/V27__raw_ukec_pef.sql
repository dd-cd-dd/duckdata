-- The Electoral Commission (UK) is a new source: its raw parent and the political finance database
-- under it (no data layer yet). One table per download of `dd-scrape ukec pef fetch`, named after its
-- endpoint on search.electoralcommission.org.uk, holding everything the response does
-- (docs/sourcing/ukec/PEF_political_finance.md, Raw tables). Declared here, filled by no sink yet.
create schema lake.raw.ukec;
create schema lake.raw.ukec.pef;
-- zstd (approved for the lake's parquet): long repeated text, the `es_` search strings above all.
-- Set on the schema before the creates, as V24 and V25 do, so every write uses it.
call lake.set_option('parquet_compression', 'zstd', schema => 'raw.ukec.pef');
-- No inlined rows: the struct lists and the blob are types dd_flock cannot rebuild inlined
-- (docs/dev/lake-patterns.md, Constraints and schema). Before the creates, as in V19.
call lake.set_option('data_inlining_row_limit', 0, schema => 'raw.ukec.pef');

-- One row per search response: the wrapper around `Result`, whose rows are the six tables below.
-- `searchtype` and `start` are the request's (`/api/search/{searchType}?start=`); `summary` was null
-- on every page, so its type is a guess.
create table lake.raw.ukec.pef.search (
    searchtype varchar not null,
    start bigint not null,
    publisher varchar not null,
    generated varchar not null,
    resultsettype varchar not null,
    total bigint not null,
    summary varchar,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);

-- The six registers: every key of a `Result` row under its own name in lowercase, typed as the JSON
-- types it (string varchar, integer bigint, decimal double, true/false boolean). A date stays the
-- `/Date(ms)/` text sent. A list of objects is a struct list, null where the source sends null and
-- empty where it sends []. The server's key order is not stable (it differed between two responses
-- hours apart), so the columns are the CSV export's in its order, then the keys only the JSON has
-- in the order of run 20261221T010659Z: land by name. `start` is the page of `search` that held the
-- row. `not null` is a key with a value on every row of that run.
create table lake.raw.ukec.pef.search_donations (
    ecref varchar not null,
    regulatedentityname varchar not null,
    regulatedentitytype varchar not null,
    value double not null,
    accepteddate varchar,
    accountingunitname varchar,
    donorname varchar,
    accountingunitsascentralparty boolean not null,
    issponsorship boolean not null,
    donorstatus varchar not null,
    regulateddoneetype varchar,
    companyregistrationnumber varchar,
    postcode varchar,
    donationtype varchar not null,
    natureofdonation varchar,
    purposeofvisit varchar,
    donationaction varchar,
    receiveddate varchar,
    reporteddate varchar,
    isreportedprepoll boolean,
    reportingperiodname varchar not null,
    isbequest boolean not null,
    isaggregation boolean not null,
    regulatedentityid bigint not null,
    accountingunitid bigint,
    donorid bigint,
    campaigningname varchar,
    registername varchar,
    isirishsource boolean,
    id bigint not null,
    reportingperiodtype varchar not null,
    publisheddate varchar,
    positionstandingfor varchar,
    returneddate varchar,
    mannerinwhichmade varchar,
    attemptedconcealment boolean,
    detailsofconcealmentrevealed varchar,
    dealtwithdate varchar,
    donationreceiver varchar,
    reasonforimpermissibility varchar,
    explanatorynotes varchar,
    destination varchar,
    startdate varchar,
    enddate varchar,
    cashvalue double,
    noncashvalue double,
    isanonymous boolean not null,
    line1 varchar,
    line2 varchar,
    line3 varchar,
    line4 varchar,
    town varchar,
    county varchar,
    country varchar,
    trustcreatorstatus varchar,
    trustname varchar,
    trustcreateddate varchar,
    trustcreatorname varchar,
    returnitemtypeid bigint not null,
    regulatedentitytypeid bigint not null,
    regulateddoneetypeid bigint,
    donorstatusid bigint,
    registerid bigint,
    returnitemid bigint not null,
    reportingperiodid bigint not null,
    es_analysedquerystring varchar not null,
    es_notanalyzedquerystring varchar not null,
    regulatedentitytypeshortcode varchar not null,
    start bigint not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);

create table lake.raw.ukec.pef.search_loans (
    ecref varchar not null,
    regulatedentityname varchar not null,
    regulatedentitytype varchar not null,
    value double not null,
    loanstatus varchar not null,
    startdate varchar not null,
    accountingunitname varchar,
    loanparticipantname varchar not null,
    loanparticipanttype varchar not null,
    companyregistrationnumber varchar,
    postcode varchar,
    loantype varchar not null,
    rateofinterestdescription varchar,
    amountrepaid double not null,
    amountconverted double not null,
    amountoutstanding double not null,
    enddate varchar,
    daterepaid varchar,
    dateeclastnotified varchar not null,
    isreportedprepoll boolean,
    reportingperiodname varchar not null,
    isaggregation boolean not null,
    regulatedentityid bigint not null,
    accountingunitid bigint,
    loanparticipantid bigint not null,
    campaigningname varchar,
    registername varchar,
    isirishsource boolean not null,
    id bigint not null,
    reportingperiodtype varchar not null,
    publisheddate varchar not null,
    natureofloan varchar not null,
    natureofloannotes varchar,
    loanrepaymentterm varchar,
    loanaction varchar,
    loanactiondate varchar,
    loanactionnotes varchar,
    reasonparticipantisunauthorised varchar,
    connectedloantransaction varchar,
    hassecuritybeengiven boolean not null,
    interestaddedtoprincipal boolean not null,
    interestratefixed boolean not null,
    securitygivesrightsoverproperty boolean not null,
    natureofproperty varchar,
    natureofpropertynotes varchar,
    considerationtoparticipant boolean not null,
    considerationamount double,
    additionalinformation varchar,
    isanonymous boolean not null,
    line1 varchar,
    line2 varchar,
    line3 varchar,
    line4 varchar,
    town varchar,
    county varchar,
    country varchar,
    donorstatus varchar not null,
    donorstatusid bigint not null,
    borrowingtype bigint not null,
    regulatedentitytypeid bigint not null,
    registerid bigint,
    history struct(
        currentreturnitemid bigint,
        returnitemid bigint,
        loanvalue double,
        changeeffectivedate varchar,
        changetype varchar,
        amountpaid double,
        amountconvertedtodonation double
    )[] not null,
    returnitemid bigint not null,
    reportingperiodid bigint not null,
    es_analysedquerystring varchar not null,
    es_notanalyzedquerystring varchar not null,
    regulatedentitytypeshortcode varchar not null,
    start bigint not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);

create table lake.raw.ukec.pef.search_accounts (
    ecref varchar not null,
    regulatedentityname varchar not null,
    accountingunitname varchar,
    registername varchar,
    reportingperioddescription varchar not null,
    totalincome double not null,
    totalexpenditure double not null,
    netassets double not null,
    netliabilities double not null,
    submitteddate varchar not null,
    publisheddate varchar not null,
    financialyearend varchar,
    bandname varchar not null,
    soatype varchar,
    soaredacteddocumentid bigint,
    id bigint not null,
    registerid bigint,
    returnitemtypeid bigint not null,
    returnitemtypename varchar,
    reportingperiodtype varchar not null,
    incomemembership double not null,
    incomeaffiliations double not null,
    incomedonations double not null,
    incomebranch double not null,
    incomefundraising double not null,
    incomeinvestment double not null,
    incometransfersin double not null,
    incomepropertyrentalofficeservices double not null,
    incomesaleofassets double not null,
    incomecommercialactivities double not null,
    incomegrant double not null,
    incomeconference double not null,
    incomeunrealisedgainslosses double not null,
    incomemisc double not null,
    incomemiscnotes varchar,
    expenditurepremises double not null,
    expenditureoffice double not null,
    expenditurebranch double not null,
    expenditurestaff double not null,
    expendituretransfersout double not null,
    expenditurecampaigning double not null,
    expenditurefundraising double not null,
    expenditurefinancingchargestaxation double not null,
    expendituredepreciation double not null,
    expenditurecommercialactivities double not null,
    expenditureconferenceexpenditure double not null,
    expendituremisc double not null,
    expendituremiscnotes varchar,
    expendituredisposalofassets double not null,
    surplusdeficit double not null,
    assetsloanspurchase double not null,
    assetsloanssale double not null,
    assetsloansnewloanundertakings double not null,
    assetsloanscapitalrepaymentofloans double not null,
    assetsloansnetassetsliabilities double not null,
    fixedassetsproperty double not null,
    fixedassetsfixturesfittings double not null,
    fixedassetsofficeequipment double not null,
    fixedassetsinvestmentproperty double not null,
    fixedassetsotherinvestments double not null,
    fixedassetsotherinvestmentsnotes varchar,
    fixedassetstotal double not null,
    currentassetscashinhand double not null,
    currentassetsstock double not null,
    currentassetsdebtorsprepayments double not null,
    currentassetsother double not null,
    currentassetsothernotes varchar,
    currentassetstotal double not null,
    liabilitiescreditorsaccruals double,
    liabilitiesloansoutstanding double not null,
    liabilitiesprovisions double not null,
    liabilitiestotal double not null,
    netassetsliabilities double not null,
    reservesaccumulatedfundbfwd double not null,
    reservessurplusdeficit double not null,
    reservesassetvalueadjustments double not null,
    reservesaccumulatedfundcfwd double not null,
    reservesassetrevaluationreserve double not null,
    reservesotherfunds double not null,
    reservesotherfundsnotes varchar,
    reservestotal double not null,
    cashflownetcashinflowoutflow double not null,
    cashflowservicingofinvestment double not null,
    cashflowreturnsoninvestment double not null,
    cashflowtax double not null,
    cashflowcapitalexpenditureotheractivities double not null,
    cashflowincreasedecreaseincash double not null,
    gainslossessurplusdeficitforyear double not null,
    gainslossesreevaluation double not null,
    gainslossesactuarialgainloss double not null,
    gainslossestotal double not null,
    reportingperiodtypeid bigint not null,
    soabandid bigint not null,
    soatypeid bigint,
    statementofaccountsreturnid bigint not null,
    regulatedentityid bigint not null,
    registrationstatusid bigint not null,
    es_analysedquerystring varchar not null,
    es_notanalyzedquerystring varchar not null,
    regulatedentitytypeshortcode varchar not null,
    start bigint not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);

create table lake.raw.ukec.pef.search_spending (
    ecref varchar not null,
    regulatedentityname varchar not null,
    reportingperiodname varchar not null,
    regulatedentitytype varchar not null,
    totalexpenditure double not null,
    dateincurred varchar,
    expensecategoryname varchar,
    suppliername varchar not null,
    fulladdress varchar not null,
    amountinengland double not null,
    amountinscotland double not null,
    amountinwales double not null,
    amountinnorthernireland double not null,
    dateofclaimforpayment varchar,
    datepaid varchar,
    regulatedentityid bigint not null,
    supplierid bigint not null,
    jointcampaignname varchar,
    unregisteredcampaignername varchar,
    campaigningname varchar,
    isoutsidesection75 boolean not null,
    registerid bigint,
    returnitemtypeid bigint not null,
    returnitemtypename varchar not null,
    reportingperiodtype varchar not null,
    returnsubmitteddate varchar,
    returnitemsubmitteddate varchar,
    publisheddate varchar,
    dateexpenseuntil varchar,
    dateinvoicereceived varchar,
    amountpaid double,
    line1 varchar,
    line2 varchar,
    line3 varchar,
    line4 varchar,
    town varchar,
    countyname varchar,
    postcode varchar,
    countryname varchar,
    isindividual boolean not null,
    additionalinformation varchar,
    electiontypeid bigint not null,
    regulatedentitytypeid bigint not null,
    jointcampaigners struct(
        campaignername varchar,
        jointcampaignname varchar
    )[] not null,
    returnitemid bigint not null,
    reportingperiodid bigint not null,
    istargetedspending boolean,
    redactedsupportinginvoiceid bigint,
    id bigint not null,
    es_analysedquerystring varchar not null,
    es_notanalyzedquerystring varchar not null,
    regulatedentitytypeshortcode varchar not null,
    start bigint not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);

create table lake.raw.ukec.pef.search_registrations (
    ecref varchar not null,
    regulatedentityname varchar not null,
    regulatedentitytypename varchar not null,
    registrationstatusname varchar not null,
    registername varchar,
    entitystatusname varchar,
    referendumname varchar,
    designationstatusname varchar,
    companyregistrationnumber varchar,
    assetliabilitystatusname varchar not null,
    approveddate varchar not null,
    fieldingcandidatesinengland boolean not null,
    fieldingcandidatesinscotland boolean not null,
    fieldingcandidatesinwales boolean not null,
    fieldingcandidatesminorparty boolean not null,
    referendumoutcome varchar,
    campaigningname varchar,
    financialyearend varchar,
    islowertier boolean,
    id bigint not null,
    regulatedentitystatusname varchar not null,
    registernameminorparty varchar,
    datelastpartynamechangeapproved varchar,
    lapseddate varchar,
    line1 varchar,
    line2 varchar,
    line3 varchar,
    line4 varchar,
    town varchar,
    county varchar,
    postcode varchar,
    country varchar,
    isgibraltarparty boolean not null,
    exemptfromparliamentaryelectionreturns boolean,
    exemptfromquarterlydonationreturns boolean not null,
    exemptfromquarterlytransactionreturns boolean not null,
    displaynipartyreturnexemptions boolean not null,
    officers struct(
        name varchar,
        role varchar,
        regulatedentityroleid bigint,
        regulatedentityid bigint
    )[] not null,
    partydescriptions struct(
        description varchar,
        translation varchar,
        regulatedentityid bigint,
        datedescriptionfirstapproved varchar
    )[],
    accountingunits struct(
        name varchar,
        address varchar,
        treasurer varchar,
        secondofficer varchar,
        regulatedentityid bigint
    )[],
    partyemblems struct(
        partyemblemid bigint,
        monochromedescription varchar,
        dateemblemfirstapproved varchar,
        id bigint,
        ecref varchar,
        regulatedentitytypeshortcode varchar,
        es_analysedquerystring varchar,
        es_notanalyzedquerystring varchar
    )[],
    thirdpartyparticipators struct(
        participatorname varchar,
        regulatedentityid bigint,
        thirdpartyparticipatorid bigint
    )[],
    targetedspendingthirdparties struct(
        targetedspendingthirdpartyid bigint,
        regulatedentityid bigint,
        election varchar,
        electiontype varchar,
        thirdpartyname varchar,
        electionid bigint
    )[],
    es_analysedquerystring varchar not null,
    es_notanalyzedquerystring varchar not null,
    regulatedentityid bigint not null,
    regulatedentitytypeid bigint not null,
    regulatedentityabbreviation varchar not null,
    regulatedentitystatusid bigint not null,
    registrationstatusid bigint not null,
    assetliabilitystatus bigint not null,
    fieldingcandidatesineurope boolean not null,
    referendumid bigint,
    designationstatusid bigint,
    registerid bigint,
    thirdpermstatusid bigint,
    thirdpermstatusname varchar,
    regulatedentityalternatename varchar,
    lastislowertierchangedate varchar,
    regulatedentitytypeshortcode varchar not null,
    start bigint not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);

create table lake.raw.ukec.pef.search_assetsandliabilities (
    ecref varchar not null,
    regulatedentityname varchar not null,
    regulatedentitytypename varchar not null,
    registrationstatusname varchar not null,
    registername varchar not null,
    approveddate varchar not null,
    assetliabilitystatusname varchar not null,
    assettotal double not null,
    liabilitytotal double not null,
    fieldingcandidatesinengland boolean not null,
    fieldingcandidatesinscotland boolean not null,
    fieldingcandidatesinwales boolean not null,
    id bigint not null,
    assetfixedproperty double not null,
    assetfixedfixturesfittings double not null,
    assetfixedofficeequipment double not null,
    assetfixedinvestmentproperty double not null,
    assetfixedotherinvestments double not null,
    assetfixedtotal double not null,
    assetfixednotes varchar,
    assetcurrentcash double not null,
    assetcurrentstockinventory double not null,
    assetcurrentdebtors double not null,
    assetcurrenttotal double not null,
    assetcurrentnotes varchar,
    liabilitybankloansoverdrafts double not null,
    liabilityotherloans double not null,
    liabilitytradecreditors double not null,
    assetliabilitynettotal double not null,
    liabilitynotes varchar,
    es_analysedquerystring varchar not null,
    es_notanalyzedquerystring varchar not null,
    regulatedentityid bigint not null,
    regulatedentitytypeid bigint not null,
    regulatedentityabbreviation varchar not null,
    regulatedentitystatusid bigint not null,
    registrationstatusid bigint not null,
    registerid bigint not null,
    assetliabilitystatus bigint not null,
    regulatedentitytypeshortcode varchar not null,
    start bigint not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);

-- The four period lists, one row per period: `searchtype` is the list's (`/api/ReportingPeriods/
-- {searchType}`: Donations, Loans, Accounts, Spending), then the 20 keys of a period as sent.
create table lake.raw.ukec.pef.reportingperiods (
    searchtype varchar not null,
    reportingperiodid bigint not null,
    reportingperiodtypeid bigint not null,
    reportingperiodtypename varchar not null,
    reportingperioddescription varchar not null,
    reportingperiodstartdate varchar not null,
    reportingperiodenddate varchar,
    returntypeid bigint not null,
    returntypedescription varchar not null,
    electionid bigint,
    electionname varchar,
    electiontypeid bigint,
    electiontype varchar,
    referendumid bigint,
    referendumname varchar,
    isregulatedperiod boolean not null,
    id bigint not null,
    ecref varchar,
    regulatedentitytypeshortcode varchar,
    es_analysedquerystring varchar not null,
    es_notanalyzedquerystring varchar not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);

-- One row per emblem image, the response body as served: `partyemblemid` is the request's
-- (`/Api/Registrations/Emblems/{PartyEmblemId}`). The image type is in the bytes.
create table lake.raw.ukec.pef.registrations_emblems (
    partyemblemid bigint not null,
    content blob not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);

-- The CSV exports: every cell as text, null where the cell is empty and unquoted, '' where it is
-- quoted and empty. Money keeps its pound sign and commas, a date is DD/MM/YYYY. Donations come as
-- one file per accepted year and spending as one per reporting period, so those two tables carry
-- the cache file's name (`csv_Donations_accepted_2025`, `csv_Spending_period_3863`) in `filename`
-- and are partitioned by it. `not null` is a column with a value on every row of the same run, and
-- on every row of the register's search pages where they have the key.
create table lake.raw.ukec.pef.csv_donations (
    ecref varchar not null,
    regulatedentityname varchar not null,
    regulatedentitytype varchar not null,
    value varchar not null,
    accepteddate varchar,
    accountingunitname varchar,
    donorname varchar,
    accountingunitsascentralparty varchar not null,
    issponsorship varchar not null,
    donorstatus varchar not null,
    regulateddoneetype varchar,
    companyregistrationnumber varchar,
    postcode varchar,
    donationtype varchar not null,
    natureofdonation varchar,
    purposeofvisit varchar,
    donationaction varchar,
    receiveddate varchar,
    reporteddate varchar,
    isreportedprepoll varchar,
    reportingperiodname varchar not null,
    isbequest varchar not null,
    isaggregation varchar not null,
    regulatedentityid varchar not null,
    accountingunitid varchar,
    donorid varchar,
    campaigningname varchar,
    registername varchar,
    isirishsource varchar,
    filename varchar not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);

create table lake.raw.ukec.pef.csv_loans (
    ecref varchar not null,
    regulatedentityname varchar not null,
    regulatedentitytype varchar not null,
    value varchar not null,
    loanstatus varchar not null,
    startdate varchar not null,
    accountingunitname varchar,
    loanparticipantname varchar not null,
    loanparticipanttype varchar not null,
    companyregistrationnumber varchar,
    postcode varchar,
    loantype varchar not null,
    rateofinterestdescription varchar,
    amountrepaid varchar not null,
    amountconverted varchar not null,
    amountoutstanding varchar not null,
    enddate varchar,
    daterepaid varchar,
    dateeclastnotified varchar not null,
    isreportedprepoll varchar,
    reportingperiodname varchar not null,
    isaggregation varchar not null,
    regulatedentityid varchar not null,
    accountingunitid varchar,
    loanparticipantid varchar not null,
    campaigningname varchar,
    registername varchar,
    isirishsource varchar not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);

create table lake.raw.ukec.pef.csv_accounts (
    ecref varchar not null,
    regulatedentityname varchar not null,
    accountingunitname varchar,
    registername varchar,
    reportingperioddescription varchar not null,
    totalincome varchar not null,
    totalexpenditure varchar not null,
    netassets varchar not null,
    netliabilities varchar not null,
    submitteddate varchar not null,
    publisheddate varchar not null,
    financialyearend varchar,
    bandname varchar not null,
    soatype varchar,
    soaredacteddocumentid varchar,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);

create table lake.raw.ukec.pef.csv_spending (
    ecref varchar not null,
    regulatedentityname varchar not null,
    reportingperiodname varchar not null,
    regulatedentitytype varchar not null,
    totalexpenditure varchar not null,
    dateincurred varchar,
    expensecategoryname varchar,
    suppliername varchar not null,
    fulladdress varchar not null,
    amountinengland varchar not null,
    amountinscotland varchar not null,
    amountinwales varchar not null,
    amountinnorthernireland varchar not null,
    dateofclaimforpayment varchar,
    datepaid varchar,
    regulatedentityid varchar not null,
    supplierid varchar not null,
    jointcampaignname varchar,
    unregisteredcampaignername varchar,
    campaigningname varchar,
    isoutsidesection75 varchar not null,
    filename varchar not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);

create table lake.raw.ukec.pef.csv_registrations (
    ecref varchar not null,
    regulatedentityname varchar not null,
    regulatedentitytypename varchar not null,
    registrationstatusname varchar not null,
    registername varchar,
    entitystatusname varchar,
    referendumname varchar,
    designationstatusname varchar,
    companyregistrationnumber varchar,
    assetliabilitystatusname varchar not null,
    approveddate varchar not null,
    fieldingcandidatesinengland varchar not null,
    fieldingcandidatesinscotland varchar not null,
    fieldingcandidatesinwales varchar not null,
    fieldingcandidatesminorparty varchar not null,
    referendumoutcome varchar,
    campaigningname varchar,
    financialyearend varchar,
    islowertier varchar,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);

create table lake.raw.ukec.pef.csv_registrations_descriptions (
    ecref varchar not null,
    regulatedentityname varchar not null,
    regulatedentitytypename varchar not null,
    registrationstatusname varchar not null,
    registername varchar,
    entitystatusname varchar,
    referendumname varchar,
    designationstatusname varchar,
    companyregistrationnumber varchar,
    assetliabilitystatusname varchar not null,
    approveddate varchar not null,
    fieldingcandidatesinengland varchar not null,
    fieldingcandidatesinscotland varchar not null,
    fieldingcandidatesinwales varchar not null,
    fieldingcandidatesminorparty varchar not null,
    referendumoutcome varchar,
    campaigningname varchar,
    description varchar,
    descriptiontranslation varchar,
    datedescriptionfirstapproved varchar,
    financialyearend varchar,
    islowertier varchar,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);

create table lake.raw.ukec.pef.csv_assetsandliabilities (
    ecref varchar not null,
    regulatedentityname varchar not null,
    regulatedentitytypename varchar not null,
    registrationstatusname varchar not null,
    registername varchar not null,
    approveddate varchar not null,
    assetliabilitystatusname varchar not null,
    assettotal varchar not null,
    liabilitytotal varchar not null,
    fieldingcandidatesinengland varchar not null,
    fieldingcandidatesinscotland varchar not null,
    fieldingcandidatesinwales varchar not null,
    dd_effective_date date not null,
    dd_as_at_date timestamptz not null,
    dd_sourced_at timestamptz not null
);

-- An emblem is up to 1.5 MB, and a default row group would hold all 1,546 in one 58 MiB file, over
-- the Pages limit of 25 MiB. Row groups of 4 MB keep a file to V11's 15 MB target plus one of them:
-- the run's emblems landed as 4 files, the largest 15.5 MiB. By bytes, not rows: a row group never
-- closes inside a 2,048-row vector, so 32 rows asked for still wrote one group.
call lake.set_option(
    'parquet_row_group_size_bytes', '4MB', schema => 'raw.ukec.pef', table_name => 'registrations_emblems'
);

comment on table lake.raw.ukec.pef.search is
'Check a search crawl page by page: its totals and clocks

One row per /api/search/{searchtype} response, at most 50 result rows each
total is the register''s size when the page was made: one value a crawl
generated is the server''s clock, within a second of dd_as_at_date
The page''s rows are in search_<searchtype>, joined on start';

comment on table lake.raw.ukec.pef.search_donations is
'Donations to UK parties and donees, every field as sent

One row per reported donation (ecref): the 68 keys of /api/search/Donations
Only here: the undated rows, publisheddate, donor addresses, returned gifts
Dates are /Date(ms)/ text at UK midnight, money a double: parse before use
Pre-poll reports repeat quarterly rows under another ecref: see the docs
Public funds count as donations (donationtype): drop them for private money';

comment on table lake.raw.ukec.pef.search_loans is
'Loans to UK parties and donees, with every change reported

One row per loan, credit facility or security (ecref): 67 keys as sent
history lists each repayment, conversion to a donation and change of terms
Amounts are today''s state: amountrepaid, amountconverted, amountoutstanding
Dates are /Date(ms)/ text at UK midnight; csv_loans has 28 of the keys';

comment on table lake.raw.ukec.pef.search_accounts is
'UK party annual accounts, itemised income, costs and assets

One row per statement of accounts (ecref) of a party or accounting unit
66 money fields with notes; csv_accounts has four totals and a band
soaredacteddocumentid names the statement PDF, which is not collected
A date of /Date(-62135596800000)/ is 0001-01-01, a placeholder';

comment on table lake.raw.ukec.pef.search_spending is
'Campaign spending items of UK parties and campaigners

One row per payment, notional expense or claim (ecref) of a spending return
Itemised from the 2011 polls; earlier returns are a few category totals
Only here: invoice ids, supplier address parts and jointcampaigners
Nation amounts are unrounded shares; 1900-01-01 dates are placeholders';

comment on table lake.raw.ukec.pef.search_registrations is
'Registered UK parties and campaigners, officers and units

One row per entity (ecref), deregistered ones included: id is regulatedentityid
Six lists: officers, descriptions, accounting units, emblems, participators
and targeted spending; null where the entity type has none, [] where empty
Join other registers on regulatedentityid: names gain a deregistration note
partyemblems[].partyemblemid is the key of registrations_emblems';

comment on table lake.raw.ukec.pef.search_assetsandliabilities is
'Assets and liabilities of newly registered UK parties

One row per party that declared more than 500 pounds of either (ecref)
The items behind the two totals of csv_assetsandliabilities, with notes
Declared when applying to register, which the law asks since 2022-11-24';

comment on table lake.raw.ukec.pef.reportingperiods is
'Type and dates of the period a register row is filed under

One row per searchtype and reportingperiodid, as the search filters list them
Join a donation, loan, accounts or spending row on reportingperiodid
reportingperiodtypename marks pre-poll periods, which repeat quarterly rows
Dates are /Date(ms)/ text; an end is 23:59:59.997 UK time or midnight';

comment on table lake.raw.ukec.pef.registrations_emblems is
'UK party emblem images, the bytes as served

One row per partyemblemid of search_registrations.partyemblems
JPEG, GIF, PNG or BMP: the type is in the first bytes, no column names it
Some images are byte-identical under several ids';

comment on table lake.raw.ukec.pef.csv_donations is
'Donations as the search page exports them, as text

One row per donation with an accepted date (ecref), 29 columns
One filename per accepted year; undated donations are in no file
Every cell is in search_donations, typed and with more keys: read that first
Money is text with a pound sign and commas, a date is DD/MM/YYYY';

comment on table lake.raw.ukec.pef.csv_loans is
'Loans as the search page exports them, as text

One row per loan (ecref), 28 columns, the current amounts only
Every cell is in search_loans, which adds the history: read that first
Money is text with a pound sign and commas, a date is DD/MM/YYYY';

comment on table lake.raw.ukec.pef.csv_accounts is
'Party accounts as the search page exports them, as text

One row per statement of accounts (ecref), 15 columns: four totals and a band
No regulatedentityid: search_accounts has it and the itemised figures
Money is text with a pound sign and commas, a date is DD/MM/YYYY
A date of 01/01/0001 is a placeholder';

comment on table lake.raw.ukec.pef.csv_spending is
'Campaign spending as the search page exports it, as text

One row per spending item (ecref), 21 columns
One filename per reporting period: its number is the reportingperiodid
Every cell is in search_spending, typed and with more keys: read that first
Money is rounded to pence here; a date of 01/01/1900 is a placeholder';

comment on table lake.raw.ukec.pef.csv_registrations is
'Registered entities as the search page exports them, as text

One row per party or campaigner (ecref), 19 columns
No officers, units, emblems or address: search_registrations has them
The number in ecref is the regulatedentityid of the other registers';

comment on table lake.raw.ukec.pef.csv_registrations_descriptions is
'Party descriptions as the search page exports them, as text

One row per description of a party or minor party, 22 columns
A party with none has one row with null description columns
No key: ecref and description repeat where only the translation differs
The same descriptions are search_registrations.partydescriptions';

comment on table lake.raw.ukec.pef.csv_assetsandliabilities is
'Party asset and liability totals as exported, as text

One row per party that declared more than 500 pounds of either (ecref)
12 columns, two totals; search_assetsandliabilities itemises them
Money is text with a pound sign and commas, a date is DD/MM/YYYY';

-- By filename: a sink replaces one file's rows. Last, as the linter's duckdb dialect stops at the
-- first set partitioned by.
alter table lake.raw.ukec.pef.csv_donations set partitioned by (filename);
alter table lake.raw.ukec.pef.csv_spending set partitioned by (filename);
