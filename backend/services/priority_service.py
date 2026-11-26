def calculate_priority(risk_level, concerns):
    """
    Determines workflow priority. 
    This is separate from cardiovascular risk level.
    """
    # Priority logic
    priority_score = 0
    
    # Risk base
    if risk_level == 'High':
        priority_score += 3
    elif risk_level == 'Moderate':
        priority_score += 1
        
    # Concerns
    priority_score += len(concerns)
    
    # Specific urgent concerns
    urgent_flags = ['chest discomfort', 'immediate review', 'data quality warning']
    for c in concerns:
        for flag in urgent_flags:
            if flag in c.lower():
                priority_score += 2
                
    if priority_score >= 5:
        return 'High Priority'
    elif priority_score >= 2:
        return 'Medium Priority'
    else:
        return 'Normal Priority'
