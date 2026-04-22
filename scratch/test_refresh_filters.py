def build_query_filter(args):
    """
    args: Namespace object containing year, month, quarter, start_date, end_date
    Returns (where_clause, params)
    """
    conditions = ["extra_json LIKE '%header_backfill_candidates%'"]
    params = []
    
    if args.year:
        conditions.append("SUBSTR(race_date, 1, 4) = ?")
        params.append(str(args.year))
        
    if args.quarter:
        q = int(args.quarter)
        if q == 1: months = ('01', '02', '03')
        elif q == 2: months = ('04', '05', '06')
        elif q == 3: months = ('07', '08', '09')
        elif q == 4: months = ('10', '11', '12')
        else: raise ValueError("Invalid quarter")
        
        placeholders = ', '.join(['?'] * len(months))
        conditions.append(f"SUBSTR(race_date, 5, 2) IN ({placeholders})")
        params.extend(months)
    elif args.month:
        # Support comma-separated months
        months = [m.strip().zfill(2) for m in str(args.month).split(',')]
        placeholders = ', '.join(['?'] * len(months))
        conditions.append(f"SUBSTR(race_date, 5, 2) IN ({placeholders})")
        params.extend(months)

    if args.start_date:
        conditions.append("race_date >= ?")
        params.append(args.start_date)
    if args.end_date:
        conditions.append("race_date <= ?")
        params.append(args.end_date)
        
    return "WHERE " + " AND ".join(conditions), params

# Simple Unit Tests
class MockArgs:
    def __init__(self, **kwargs):
        self.year = kwargs.get('year')
        self.month = kwargs.get('month')
        self.quarter = kwargs.get('quarter')
        self.start_date = kwargs.get('start_date')
        self.end_date = kwargs.get('end_date')

def test_filters():
    print("Testing Filter Builder...")
    
    # Test 1: Year only
    w, p = build_query_filter(MockArgs(year=2025))
    assert "SUBSTR(race_date, 1, 4) = ?" in w and p == ["2025"]
    print("Test 1 Passed")
    
    # Test 2: Quarter 1
    w, p = build_query_filter(MockArgs(year=2025, quarter=1))
    assert "IN (?, ?, ?)" in w and p == ["2025", "01", "02", "03"]
    print("Test 2 Passed")
    
    # Test 3: Multiple months
    w, p = build_query_filter(MockArgs(month="1, 4, 7"))
    assert "IN (?, ?, ?)" in w and p == ["01", "04", "07"]
    print("Test 3 Passed")

if __name__ == "__main__":
    test_filters()
