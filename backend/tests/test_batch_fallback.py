import sys, pathlib
path = str(pathlib.Path(__file__).parents[1])
sys.path.insert(0, path)
from core.batch_processor import _one

def test_no_usn():
    pb = b"fake pdf content"
    fname = "test_paper.pdf"
    rows = []
    
    # Mock evaluate_student to return success but no USN
    def mock_evaluate_student(pb, fname, rows):
        return {'student': {}, 'question_results': []}
        
    import core.batch_processor
    core.batch_processor.evaluate_student = mock_evaluate_student
    
    # Mock save_evaluation to always succeed
    def mock_save_evaluation(*args): return 999
    core.batch_processor.save_evaluation = mock_save_evaluation
    
    # Mock already_evaluated to always return False
    def mock_already_evaluated(*args): return False
    core.batch_processor.already_evaluated = mock_already_evaluated
    
    status, fname_out, detail, eid = _one((fname, pb))
    print(f"Status: {status}")
    print(f"Detail (USN): {detail}")
    print(f"EID: {eid}")
    
    if status == 'success' and detail.startswith('TEMP-'):
        print("Test Passed: Falling back to TEMP USN worked.")
    else:
        print("Test Failed.")

if __name__ == "__main__":
    test_no_usn()
