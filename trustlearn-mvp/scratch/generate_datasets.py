"""Script to generate synthetic and verified datasets for TrustLearn MVP Milestone 2."""

import csv
import os

DATASETS_DIR = os.path.join(os.path.dirname(__file__), "..", "datasets")
DOCS_DIR = os.path.join(os.path.dirname(__file__), "..", "docs")

os.makedirs(DATASETS_DIR, exist_ok=True)
os.makedirs(DOCS_DIR, exist_ok=True)

# ---------------------------------------------------------
# 1. TOPICS DATASET
# ---------------------------------------------------------
topics = [
    {
        "topic_id": "TOPIC_001",
        "topic_name": "Arrays",
        "subject": "Data Structures",
        "description": "Fundamental contiguous memory data structures storing ordered elements accessible by index.",
        "difficulty": "easy",
        "prerequisite_topic_ids": ""
    },
    {
        "topic_id": "TOPIC_002",
        "topic_name": "Strings",
        "subject": "Data Structures",
        "description": "Sequence of characters, string immutability, and string pattern searching operations.",
        "difficulty": "easy",
        "prerequisite_topic_ids": "TOPIC_001"
    },
    {
        "topic_id": "TOPIC_003",
        "topic_name": "Searching",
        "subject": "Algorithms",
        "description": "Linear search and binary search algorithms for finding elements in collections.",
        "difficulty": "easy",
        "prerequisite_topic_ids": "TOPIC_001"
    },
    {
        "topic_id": "TOPIC_004",
        "topic_name": "Sorting",
        "subject": "Algorithms",
        "description": "Comparison and non-comparison sorting algorithms including QuickSort and MergeSort.",
        "difficulty": "medium",
        "prerequisite_topic_ids": "TOPIC_001"
    },
    {
        "topic_id": "TOPIC_005",
        "topic_name": "Hashing",
        "subject": "Data Structures",
        "description": "Hash tables, hash functions, load factors, and collision resolution techniques.",
        "difficulty": "medium",
        "prerequisite_topic_ids": "TOPIC_001"
    },
    {
        "topic_id": "TOPIC_006",
        "topic_name": "Linked Lists",
        "subject": "Data Structures",
        "description": "Linear data structures where elements are stored in nodes pointing to adjacent nodes.",
        "difficulty": "medium",
        "prerequisite_topic_ids": "TOPIC_001"
    },
    {
        "topic_id": "TOPIC_007",
        "topic_name": "Stacks",
        "subject": "Data Structures",
        "description": "Last-In-First-Out (LIFO) abstract data type for call stacks and expression parsing.",
        "difficulty": "medium",
        "prerequisite_topic_ids": "TOPIC_006"
    },
    {
        "topic_id": "TOPIC_008",
        "topic_name": "Queues",
        "subject": "Data Structures",
        "description": "First-In-First-Out (FIFO) abstract data type for task scheduling and buffering.",
        "difficulty": "medium",
        "prerequisite_topic_ids": "TOPIC_006"
    },
    {
        "topic_id": "TOPIC_009",
        "topic_name": "Recursion",
        "subject": "Programming Concepts",
        "description": "Functions calling themselves to solve subproblems, base cases, and stack frames.",
        "difficulty": "medium",
        "prerequisite_topic_ids": "TOPIC_007"
    },
    {
        "topic_id": "TOPIC_010",
        "topic_name": "Trees",
        "subject": "Data Structures",
        "description": "Hierarchical tree structures including binary trees, BSTs, and tree traversals.",
        "difficulty": "hard",
        "prerequisite_topic_ids": "TOPIC_006|TOPIC_007"
    },
    {
        "topic_id": "TOPIC_011",
        "topic_name": "Graphs",
        "subject": "Data Structures",
        "description": "Networks of vertices connected by edges, graph representations, BFS, and DFS.",
        "difficulty": "hard",
        "prerequisite_topic_ids": "TOPIC_008|TOPIC_010"
    },
    {
        "topic_id": "TOPIC_012",
        "topic_name": "Dynamic Programming",
        "subject": "Algorithms",
        "description": "Algorithmic technique solving complex problems by breaking them into overlapping subproblems.",
        "difficulty": "hard",
        "prerequisite_topic_ids": "TOPIC_001|TOPIC_009"
    }
]

# ---------------------------------------------------------
# 2. STUDENTS DATASET
# ---------------------------------------------------------
student_names = [
    "Aarav Sharma", "Ananya Verma", "Rohan Gupta", "Priya Patel", "Aditya Kumar",
    "Sneha Reddy", "Vikram Singh", "Kavya Nair", "Rahul Joshi", "Meera Iyer",
    "Siddharth Rao", "Diya Malhotra", "Devansh Mehta", "Ishita Saxena", "Arjun Bhat",
    "Riya Kapoor", "Kabir Das", "Tanvi Deshmukh", "Yash Wardhan", "Pooja Hegde",
    "Karan Agarwal", "Nisha Choudhury", "Aman Tripathi", "Shreya Pillai", "Harsh Vardhan",
    "Neha Kulkarni", "Varun Shenoy", "Simran Bajaj", "Manish Pandey", "Deepika Roy",
    "Gaurav Tiwari", "Bhavna Mishra", "Rishabh Bose", "Swati Nambiar", "Utkarsh Srivastava"
]

courses = ["Computer Science", "Information Technology", "Software Engineering", "Data Science"]
preferences = ["visual", "textual", "interactive", "video", "practice-oriented"]
experiences = ["beginner", "intermediate", "advanced"]

students = []
for i, name in enumerate(student_names, start=1):
    stu_id = f"STU_{i:03d}"
    course = courses[(i - 1) % len(courses)]
    semester = ((i - 1) % 6) + 1
    # Deterministic synthetic overall score
    overall_score = round(50.0 + ((i * 13) % 46) + ((i * 7) % 5) * 0.5, 1)
    pref = preferences[(i - 1) % len(preferences)]
    time_avail = 30 + ((i * 15) % 121)
    exp = experiences[(i - 1) % len(experiences)]
    
    students.append({
        "student_id": stu_id,
        "name": name,
        "course": course,
        "semester": semester,
        "overall_score": overall_score,
        "learning_preference": pref,
        "time_available_minutes": time_avail,
        "programming_experience": exp,
        "synthetic": "true"
    })

# ---------------------------------------------------------
# 3. STUDENT TOPIC PERFORMANCE DATASET
# ---------------------------------------------------------
student_performances = []
for s_idx, student in enumerate(students, start=1):
    # Assign 5 to 7 topics per student deterministically
    assigned_topics = [topics[(s_idx + t_offset) % len(topics)] for t_offset in range(6)]
    
    for t_offset, topic in enumerate(assigned_topics):
        t_id = topic["topic_id"]
        # Generate assessment score aligned with student overall performance with variation per topic
        base_score = student["overall_score"]
        variance = ((s_idx * 7 + t_offset * 11) % 35) - 17.5
        score = max(20.0, min(100.0, round(base_score + variance, 1)))
        
        # Mastery logic
        if score < 60.0:
            mastery = "weakness"
        elif score < 80.0:
            mastery = "developing"
        else:
            mastery = "mastery"
            
        questions_attempted = 10 + ((s_idx + t_offset * 3) % 11)
        questions_correct = int(round(questions_attempted * (score / 100.0)))
        # Adjust score slightly to strictly match correct/attempted ratio for consistency
        score = round((questions_correct / questions_attempted) * 100.0, 1)
        
        # Re-evaluate mastery level post adjustment
        if score < 60.0:
            mastery = "weakness"
        elif score < 80.0:
            mastery = "developing"
        else:
            mastery = "mastery"
            
        student_performances.append({
            "student_id": student["student_id"],
            "topic_id": t_id,
            "assessment_score": score,
            "mastery_level": mastery,
            "questions_attempted": questions_attempted,
            "questions_correct": questions_correct
        })

# ---------------------------------------------------------
# 4. LEARNING CONTENT DATASET
# ---------------------------------------------------------
learning_content = []
content_types = ["article", "video", "tutorial", "practice", "quiz"]
difficulties = ["beginner", "intermediate", "advanced"]

# Verified Real External Links for select external content
external_resources = [
    {
        "title": "Python Official Data Structures Guide - Lists & Arrays",
        "topic_id": "TOPIC_001",
        "content_type": "article",
        "difficulty": "beginner",
        "estimated_minutes": 20,
        "description": "Official Python documentation explaining lists, indexing, and list operations.",
        "learning_objective": "Understand how array-like lists function in Python.",
        "source_type": "official_docs",
        "source_name": "Python Software Foundation",
        "source_url": "https://docs.python.org/3/tutorial/datastructures.html",
        "synthetic": "false"
    },
    {
        "title": "Wikipedia Entry: Stack (Abstract Data Type)",
        "topic_id": "TOPIC_007",
        "content_type": "article",
        "difficulty": "intermediate",
        "estimated_minutes": 15,
        "description": "Comprehensive reference on stack structure, push/pop operations, and LIFO ordering.",
        "learning_objective": "Learn theoretical foundation of LIFO stacks.",
        "source_type": "encyclopedia",
        "source_name": "Wikipedia",
        "source_url": "https://en.wikipedia.org/wiki/Stack_(abstract_data_type)",
        "synthetic": "false"
    },
    {
        "title": "Wikipedia Entry: Queue (Abstract Data Type)",
        "topic_id": "TOPIC_008",
        "content_type": "article",
        "difficulty": "intermediate",
        "estimated_minutes": 15,
        "description": "Reference detailing FIFO queues, enqueue/dequeue mechanics, and application areas.",
        "learning_objective": "Master queue semantics and FIFO operations.",
        "source_type": "encyclopedia",
        "source_name": "Wikipedia",
        "source_url": "https://en.wikipedia.org/wiki/Queue_(abstract_data_type)",
        "synthetic": "false"
    },
    {
        "title": "Wikipedia Entry: Binary Search Algorithm",
        "topic_id": "TOPIC_003",
        "content_type": "tutorial",
        "difficulty": "intermediate",
        "estimated_minutes": 25,
        "description": "Detailed explanation of O(log n) binary search on sorted collections.",
        "learning_objective": "Implement logarithmic binary search on sorted arrays.",
        "source_type": "encyclopedia",
        "source_name": "Wikipedia",
        "source_url": "https://en.wikipedia.org/wiki/Binary_search_algorithm",
        "synthetic": "false"
    },
    {
        "title": "NIST DADS: Hash Table Definition",
        "topic_id": "TOPIC_005",
        "content_type": "article",
        "difficulty": "intermediate",
        "estimated_minutes": 15,
        "description": "NIST Dictionary of Algorithms and Data Structures definition of hash tables and bucket hashing.",
        "learning_objective": "Understand O(1) average time complexity in hash tables.",
        "source_type": "official_repository",
        "source_name": "NIST DADS",
        "source_url": "https://xlinux.nist.gov/dads/HTML/hashtab.html",
        "synthetic": "false"
    },
    {
        "title": "Wikipedia Entry: Linked List",
        "topic_id": "TOPIC_006",
        "content_type": "article",
        "difficulty": "intermediate",
        "estimated_minutes": 20,
        "description": "Exposition of singly and doubly linked list data structures and pointer manipulations.",
        "learning_objective": "Differentiate contiguous arrays from linked pointer nodes.",
        "source_type": "encyclopedia",
        "source_name": "Wikipedia",
        "source_url": "https://en.wikipedia.org/wiki/Linked_list",
        "synthetic": "false"
    },
    {
        "title": "Wikipedia Entry: Binary Tree",
        "topic_id": "TOPIC_010",
        "content_type": "article",
        "difficulty": "advanced",
        "estimated_minutes": 30,
        "description": "Structural properties of binary trees, node degree, and depth definitions.",
        "learning_objective": "Analyze tree height, root, and child relationships.",
        "source_type": "encyclopedia",
        "source_name": "Wikipedia",
        "source_url": "https://en.wikipedia.org/wiki/Binary_tree",
        "synthetic": "false"
    },
    {
        "title": "Wikipedia Entry: Dynamic Programming",
        "topic_id": "TOPIC_012",
        "content_type": "tutorial",
        "difficulty": "advanced",
        "estimated_minutes": 35,
        "description": "Exposition on optimal substructure and overlapping subproblems in dynamic programming.",
        "learning_objective": "Formulate DP state transitions and memoization tables.",
        "source_type": "encyclopedia",
        "source_name": "Wikipedia",
        "source_url": "https://en.wikipedia.org/wiki/Dynamic_programming",
        "synthetic": "false"
    }
]

content_id_counter = 1

# Add external resources first
for ext in external_resources:
    cid = f"CNT_{content_id_counter:03d}"
    content_id_counter += 1
    learning_content.append({
        "content_id": cid,
        "title": ext["title"],
        "topic_id": ext["topic_id"],
        "content_type": ext["content_type"],
        "difficulty": ext["difficulty"],
        "estimated_minutes": ext["estimated_minutes"],
        "description": ext["description"],
        "learning_objective": ext["learning_objective"],
        "source_type": ext["source_type"],
        "source_name": ext["source_name"],
        "source_url": ext["source_url"],
        "synthetic": ext["synthetic"]
    })

# Add synthetic resources to reach ~50 total items (approx 4 per topic)
for t in topics:
    t_id = t["topic_id"]
    t_name = t["topic_name"]
    
    modules = [
        ("Foundations of " + t_name, "beginner", "tutorial", 15, f"Interactive introduction covering core mechanics of {t_name}."),
        ("Mastering " + t_name + " Operations", "intermediate", "practice", 25, f"Hands-on coding exercises practicing key algorithms in {t_name}."),
        (t_name + " Comprehensive Quiz", "intermediate", "quiz", 10, f"Assessment testing theoretical understanding and edge cases in {t_name}."),
        ("Advanced " + t_name + " Problem Solving", "advanced", "video", 30, f"Deep-dive video explaining optimization techniques for {t_name}.")
    ]
    
    for title, diff, ctype, minutes, desc in modules:
        # Avoid duplicating exact external items
        if len(learning_content) >= 50:
            break
        cid = f"CNT_{content_id_counter:03d}"
        content_id_counter += 1
        learning_content.append({
            "content_id": cid,
            "title": title,
            "topic_id": t_id,
            "content_type": ctype,
            "difficulty": diff,
            "estimated_minutes": minutes,
            "description": desc,
            "learning_objective": f"Master key concepts and practical applications of {t_name}.",
            "source_type": "synthetic",
            "source_name": "TrustLearn Synthetic Authoring",
            "source_url": "",
            "synthetic": "true"
        })

# ---------------------------------------------------------
# 5. EVIDENCE DATASET
# ---------------------------------------------------------
evidence_records = [
    # Source-based External Evidence (synthetic = false)
    {
        "evidence_id": "EVD_001",
        "topic_id": "TOPIC_001",
        "claim": "Array elements are stored in contiguous memory locations.",
        "evidence_text": "An array is a data structure consisting of a collection of elements, each identified by at least one array index or key, stored in contiguous memory addresses.",
        "source_name": "Wikipedia - Array Data Structure",
        "source_url": "https://en.wikipedia.org/wiki/Array_(data_structure)",
        "source_type": "encyclopedia",
        "source_authority": "high",
        "retrieved_or_accessed_date": "2026-01-15",
        "synthetic": "false"
    },
    {
        "evidence_id": "EVD_002",
        "topic_id": "TOPIC_001",
        "claim": "Accessing an array element by index takes O(1) constant time.",
        "evidence_text": "Because the elements are stored contiguously, the memory address of any element can be computed directly from its index in O(1) time.",
        "source_name": "NIST Dictionary of Algorithms and Data Structures",
        "source_url": "https://xlinux.nist.gov/dads/HTML/array.html",
        "source_type": "official_repository",
        "source_authority": "high",
        "retrieved_or_accessed_date": "2026-01-15",
        "synthetic": "false"
    },
    {
        "evidence_id": "EVD_003",
        "topic_id": "TOPIC_007",
        "claim": "A stack operates on a Last-In-First-Out (LIFO) order.",
        "evidence_text": "A stack is an abstract data type that serves as a collection of elements, with two main operations: push, which adds an element, and pop, which removes the most recently added element that was not yet removed (LIFO).",
        "source_name": "Wikipedia - Stack (abstract data type)",
        "source_url": "https://en.wikipedia.org/wiki/Stack_(abstract_data_type)",
        "source_type": "encyclopedia",
        "source_authority": "high",
        "retrieved_or_accessed_date": "2026-01-15",
        "synthetic": "false"
    },
    {
        "evidence_id": "EVD_004",
        "topic_id": "TOPIC_008",
        "claim": "A queue operates on a First-In-First-Out (FIFO) order.",
        "evidence_text": "A queue is a collection of entities that are maintained in a sequence which can be modified by the addition of entities at one end and the removal from the other end (FIFO).",
        "source_name": "Wikipedia - Queue (abstract data type)",
        "source_url": "https://en.wikipedia.org/wiki/Queue_(abstract_data_type)",
        "source_type": "encyclopedia",
        "source_authority": "high",
        "retrieved_or_accessed_date": "2026-01-15",
        "synthetic": "false"
    },
    {
        "evidence_id": "EVD_005",
        "topic_id": "TOPIC_003",
        "claim": "Binary search requires a sorted array and runs in O(log n) time.",
        "evidence_text": "Binary search is a search algorithm that finds the position of a target value within a sorted array by comparing the target value to the middle element. Its time complexity is O(log n).",
        "source_name": "Wikipedia - Binary Search Algorithm",
        "source_url": "https://en.wikipedia.org/wiki/Binary_search_algorithm",
        "source_type": "encyclopedia",
        "source_authority": "high",
        "retrieved_or_accessed_date": "2026-01-15",
        "synthetic": "false"
    },
    {
        "evidence_id": "EVD_006",
        "topic_id": "TOPIC_006",
        "claim": "Linked list nodes store data and pointers to next nodes.",
        "evidence_text": "A linked list is a linear collection of data elements whose order is not given by their physical placement in memory. Instead, each element points to the next.",
        "source_name": "Wikipedia - Linked List",
        "source_url": "https://en.wikipedia.org/wiki/Linked_list",
        "source_type": "encyclopedia",
        "source_authority": "high",
        "retrieved_or_accessed_date": "2026-01-15",
        "synthetic": "false"
    },
    {
        "evidence_id": "EVD_007",
        "topic_id": "TOPIC_005",
        "claim": "Hash tables provide O(1) average time complexity for lookups.",
        "evidence_text": "In a well-designed hash table, the average time complexity for lookups, insertions, and deletions is O(1), though worst-case complexity can degrade to O(n) upon hash collisions.",
        "source_name": "Wikipedia - Hash Table",
        "source_url": "https://en.wikipedia.org/wiki/Hash_table",
        "source_type": "encyclopedia",
        "source_authority": "high",
        "retrieved_or_accessed_date": "2026-01-15",
        "synthetic": "false"
    },
    {
        "evidence_id": "EVD_008",
        "topic_id": "TOPIC_004",
        "claim": "MergeSort has a worst-case time complexity of O(n log n).",
        "evidence_text": "MergeSort is a divide-and-conquer algorithm that produces a worst-case and average-case time complexity of O(n log n).",
        "source_name": "Wikipedia - Merge Sort",
        "source_url": "https://en.wikipedia.org/wiki/Merge_sort",
        "source_type": "encyclopedia",
        "source_authority": "high",
        "retrieved_or_accessed_date": "2026-01-15",
        "synthetic": "false"
    },
    {
        "evidence_id": "EVD_009",
        "topic_id": "TOPIC_010",
        "claim": "In a Binary Search Tree, left child nodes contain values smaller than the parent node.",
        "evidence_text": "A binary search tree (BST) is a rooted binary tree data structure whose internal nodes each store a key greater than all keys in the node's left subtree and less than those in its right subtree.",
        "source_name": "Wikipedia - Binary Search Tree",
        "source_url": "https://en.wikipedia.org/wiki/Binary_search_tree",
        "source_type": "encyclopedia",
        "source_authority": "high",
        "retrieved_or_accessed_date": "2026-01-15",
        "synthetic": "false"
    },
    {
        "evidence_id": "EVD_010",
        "topic_id": "TOPIC_012",
        "claim": "Dynamic Programming requires optimal substructure and overlapping subproblems.",
        "evidence_text": "Dynamic programming is applicable when a problem exhibits optimal substructure (the optimal solution to a problem contains optimal solutions to subproblems) and overlapping subproblems.",
        "source_name": "Wikipedia - Dynamic Programming",
        "source_url": "https://en.wikipedia.org/wiki/Dynamic_programming",
        "source_type": "encyclopedia",
        "source_authority": "high",
        "retrieved_or_accessed_date": "2026-01-15",
        "synthetic": "false"
    },
    {
        "evidence_id": "EVD_011",
        "topic_id": "TOPIC_009",
        "claim": "A recursive function must have a base case to prevent infinite stack overflow.",
        "evidence_text": "Recursion terminates when a base case is met. Without a base case, the function continues executing recursive calls until call stack space is exhausted.",
        "source_name": "Wikipedia - Recursion (computer science)",
        "source_url": "https://en.wikipedia.org/wiki/Recursion_(computer_science)",
        "source_type": "encyclopedia",
        "source_authority": "high",
        "retrieved_or_accessed_date": "2026-01-15",
        "synthetic": "false"
    },
    {
        "evidence_id": "EVD_012",
        "topic_id": "TOPIC_011",
        "claim": "Breadth-First Search (BFS) uses a queue data structure.",
        "evidence_text": "Breadth-first search traverses a tree or graph level by level, utilizing a First-In-First-Out (FIFO) queue to track frontier vertices.",
        "source_name": "Wikipedia - Breadth-First Search",
        "source_url": "https://en.wikipedia.org/wiki/Breadth-first_search",
        "source_type": "encyclopedia",
        "source_authority": "high",
        "retrieved_or_accessed_date": "2026-01-15",
        "synthetic": "false"
    },
    {
        "evidence_id": "EVD_013",
        "topic_id": "TOPIC_011",
        "claim": "Depth-First Search (DFS) uses a stack or call stack recursion.",
        "evidence_text": "Depth-first search traverses as deep as possible along each branch before backtracking, utilizing a Last-In-First-Out stack or recursive execution.",
        "source_name": "Wikipedia - Depth-First Search",
        "source_url": "https://en.wikipedia.org/wiki/Depth-first_search",
        "source_type": "encyclopedia",
        "source_authority": "high",
        "retrieved_or_accessed_date": "2026-01-15",
        "synthetic": "false"
    },

    # Synthetic Evidence Records (synthetic = true, source_url = "")
    {
        "evidence_id": "EVD_014",
        "topic_id": "TOPIC_002",
        "claim": "String concatenation in Python creates a new string object in memory.",
        "evidence_text": "Because strings in Python are immutable objects, concatenating two strings creates a newly allocated string containing the combined sequence of characters.",
        "source_name": "TrustLearn Computer Science Curriculum Reference",
        "source_url": "",
        "source_type": "synthetic_curriculum",
        "source_authority": "medium",
        "retrieved_or_accessed_date": "",
        "synthetic": "true"
    },
    {
        "evidence_id": "EVD_015",
        "topic_id": "TOPIC_004",
        "claim": "Bubble sort performs adjacent element swaps until the array is fully ordered.",
        "evidence_text": "Bubble sort repeatedly steps through the list, compares adjacent elements, and swaps them if they are in the wrong order, taking O(n^2) worst-case time.",
        "source_name": "TrustLearn Computer Science Curriculum Reference",
        "source_url": "",
        "source_type": "synthetic_curriculum",
        "source_authority": "medium",
        "retrieved_or_accessed_date": "",
        "synthetic": "true"
    },
    {
        "evidence_id": "EVD_016",
        "topic_id": "TOPIC_006",
        "claim": "Inserting an element at the head of a singly linked list takes O(1) time.",
        "evidence_text": "Head insertion requires updating the new node's next pointer to the current head and updating the head reference, requiring constant O(1) operations.",
        "source_name": "TrustLearn Computer Science Curriculum Reference",
        "source_url": "",
        "source_type": "synthetic_curriculum",
        "source_authority": "medium",
        "retrieved_or_accessed_date": "",
        "synthetic": "true"
    },
    {
        "evidence_id": "EVD_017",
        "topic_id": "TOPIC_005",
        "claim": "Open addressing resolves hash collisions by searching for alternative empty buckets.",
        "evidence_text": "In open addressing, all entry records are stored in the bucket array itself. When a collision occurs, probing algorithms inspect alternative positions.",
        "source_name": "TrustLearn Computer Science Curriculum Reference",
        "source_url": "",
        "source_type": "synthetic_curriculum",
        "source_authority": "medium",
        "retrieved_or_accessed_date": "",
        "synthetic": "true"
    },
    {
        "evidence_id": "EVD_018",
        "topic_id": "TOPIC_010",
        "claim": "In-order traversal of a BST visits nodes in non-decreasing sorted order.",
        "evidence_text": "In-order tree traversal recursively visits the left subtree, the current root node, and then the right subtree, producing keys in ascending sorted order for a BST.",
        "source_name": "TrustLearn Computer Science Curriculum Reference",
        "source_url": "",
        "source_type": "synthetic_curriculum",
        "source_authority": "medium",
        "retrieved_or_accessed_date": "",
        "synthetic": "true"
    },
    {
        "evidence_id": "EVD_019",
        "topic_id": "TOPIC_003",
        "claim": "Linear search inspects array elements sequentially from index 0 to n-1.",
        "evidence_text": "Linear search checks every item in the dataset sequentially until a match is found or the end of the collection is reached, giving O(n) complexity.",
        "source_name": "TrustLearn Computer Science Curriculum Reference",
        "source_url": "",
        "source_type": "synthetic_curriculum",
        "source_authority": "medium",
        "retrieved_or_accessed_date": "",
        "synthetic": "true"
    },
    {
        "evidence_id": "EVD_020",
        "topic_id": "TOPIC_012",
        "claim": "Memoization is a top-down dynamic programming technique storing function call results.",
        "evidence_text": "Memoization optimizes recursive functions by writing calculated subproblem results into a lookup table or cache before returning them.",
        "source_name": "TrustLearn Computer Science Curriculum Reference",
        "source_url": "",
        "source_type": "synthetic_curriculum",
        "source_authority": "medium",
        "retrieved_or_accessed_date": "",
        "synthetic": "true"
    },
    {
        "evidence_id": "EVD_021",
        "topic_id": "TOPIC_002",
        "claim": "String slicing creates a substring copy of character sequences.",
        "evidence_text": "Slicing string objects extracts a range of characters specified by start, stop, and step indices.",
        "source_name": "TrustLearn Computer Science Curriculum Reference",
        "source_url": "",
        "source_type": "synthetic_curriculum",
        "source_authority": "medium",
        "retrieved_or_accessed_date": "",
        "synthetic": "true"
    },
    {
        "evidence_id": "EVD_022",
        "topic_id": "TOPIC_008",
        "claim": "Priority queues dequeue elements based on priority rather than insertion order.",
        "evidence_text": "In a priority queue, each element has an associated priority level. High priority elements are served before lower priority elements regardless of enqueue order.",
        "source_name": "TrustLearn Computer Science Curriculum Reference",
        "source_url": "",
        "source_type": "synthetic_curriculum",
        "source_authority": "medium",
        "retrieved_or_accessed_date": "",
        "synthetic": "true"
    },
    {
        "evidence_id": "EVD_023",
        "topic_id": "TOPIC_007",
        "claim": "Stack overflow occurs when pushing an element onto a full stack of fixed capacity.",
        "evidence_text": "When a stack allocated with a maximum memory threshold receives a push call without available space, a stack overflow error is triggered.",
        "source_name": "TrustLearn Computer Science Curriculum Reference",
        "source_url": "",
        "source_type": "synthetic_curriculum",
        "source_authority": "medium",
        "retrieved_or_accessed_date": "",
        "synthetic": "true"
    },
    {
        "evidence_id": "EVD_024",
        "topic_id": "TOPIC_004",
        "claim": "QuickSort chooses a pivot element to partition array elements into sub-arrays.",
        "evidence_text": "QuickSort selects a pivot element and reorders the array so elements smaller than the pivot precede it and larger elements follow it.",
        "source_name": "TrustLearn Computer Science Curriculum Reference",
        "source_url": "",
        "source_type": "synthetic_curriculum",
        "source_authority": "medium",
        "retrieved_or_accessed_date": "",
        "synthetic": "true"
    },
    {
        "evidence_id": "EVD_025",
        "topic_id": "TOPIC_001",
        "claim": "Deleting an element from the middle of an array requires shifting subsequent elements.",
        "evidence_text": "Because array memory is contiguous, removing an interior element leaves a gap that must be filled by shifting all higher-indexed elements one position left in O(n) time.",
        "source_name": "TrustLearn Computer Science Curriculum Reference",
        "source_url": "",
        "source_type": "synthetic_curriculum",
        "source_authority": "medium",
        "retrieved_or_accessed_date": "",
        "synthetic": "true"
    }
]

# ---------------------------------------------------------
# 6. VERIFICATION BENCHMARK DATASET
# ---------------------------------------------------------
verification_benchmarks = [
    # --- SUPPORTED CATEGORY ---
    {
        "benchmark_id": "BMK_001",
        "topic_id": "TOPIC_001",
        "claim": "Array elements are stored in adjacent, contiguous memory locations.",
        "expected_label": "SUPPORTED",
        "evidence_id": "EVD_001",
        "difficulty": "easy",
        "reason": "Claim directly matches evidence describing array contiguous memory placement."
    },
    {
        "benchmark_id": "BMK_002",
        "topic_id": "TOPIC_001",
        "claim": "Computing the memory address of an array element via index runs in constant time.",
        "expected_label": "SUPPORTED",
        "evidence_id": "EVD_002",
        "difficulty": "easy",
        "reason": "Evidence explicitly confirms index-based address calculation occurs in O(1) time."
    },
    {
        "benchmark_id": "BMK_003",
        "topic_id": "TOPIC_007",
        "claim": "A stack follows the Last-In-First-Out (LIFO) protocol.",
        "expected_label": "SUPPORTED",
        "evidence_id": "EVD_003",
        "difficulty": "easy",
        "reason": "Claim matches stack LIFO definition in evidence EVD_003."
    },
    {
        "benchmark_id": "BMK_004",
        "topic_id": "TOPIC_008",
        "claim": "Queues process elements according to First-In-First-Out ordering.",
        "expected_label": "SUPPORTED",
        "evidence_id": "EVD_004",
        "difficulty": "easy",
        "reason": "Claim aligns with queue FIFO sequence definition."
    },
    {
        "benchmark_id": "BMK_005",
        "topic_id": "TOPIC_003",
        "claim": "Binary search algorithm exhibits logarithmic time complexity on sorted input.",
        "expected_label": "SUPPORTED",
        "evidence_id": "EVD_005",
        "difficulty": "easy",
        "reason": "Evidence explicitly states binary search time complexity is O(log n) on sorted arrays."
    },
    {
        "benchmark_id": "BMK_006",
        "topic_id": "TOPIC_006",
        "claim": "Elements in a linked list contain references to neighboring nodes.",
        "expected_label": "SUPPORTED",
        "evidence_id": "EVD_006",
        "difficulty": "easy",
        "reason": "Evidence explains linked list elements point to next nodes."
    },
    {
        "benchmark_id": "BMK_007",
        "topic_id": "TOPIC_005",
        "claim": "Average case lookup time in hash tables is O(1).",
        "expected_label": "SUPPORTED",
        "evidence_id": "EVD_007",
        "difficulty": "easy",
        "reason": "Evidence explicitly verifies O(1) average lookup time complexity."
    },
    {
        "benchmark_id": "BMK_008",
        "topic_id": "TOPIC_004",
        "claim": "MergeSort guarantees O(n log n) performance even in worst-case scenarios.",
        "expected_label": "SUPPORTED",
        "evidence_id": "EVD_008",
        "difficulty": "medium",
        "reason": "Evidence confirms worst-case MergeSort time complexity is O(n log n)."
    },
    {
        "benchmark_id": "BMK_009",
        "topic_id": "TOPIC_010",
        "claim": "In a BST, keys in the left child subtree are smaller than the root key.",
        "expected_label": "SUPPORTED",
        "evidence_id": "EVD_009",
        "difficulty": "medium",
        "reason": "Evidence defines BST property regarding left subtree key ordering."
    },
    {
        "benchmark_id": "BMK_010",
        "topic_id": "TOPIC_012",
        "claim": "Dynamic programming is applicable when problems contain overlapping subproblems.",
        "expected_label": "SUPPORTED",
        "evidence_id": "EVD_010",
        "difficulty": "medium",
        "reason": "Evidence explicitly states dynamic programming requires overlapping subproblems."
    },
    {
        "benchmark_id": "BMK_011",
        "topic_id": "TOPIC_009",
        "claim": "Recursive functions must include a base case to avoid infinite execution.",
        "expected_label": "SUPPORTED",
        "evidence_id": "EVD_011",
        "difficulty": "easy",
        "reason": "Evidence confirms recursion terminates when base case is met."
    },
    {
        "benchmark_id": "BMK_012",
        "topic_id": "TOPIC_011",
        "claim": "Breadth-first graph traversal relies on a FIFO queue data structure.",
        "expected_label": "SUPPORTED",
        "evidence_id": "EVD_012",
        "difficulty": "medium",
        "reason": "Evidence confirms BFS uses a queue to track frontier vertices."
    },

    # --- CONTRADICTED CATEGORY ---
    {
        "benchmark_id": "BMK_013",
        "topic_id": "TOPIC_007",
        "claim": "A stack removes elements in First-In-First-Out order.",
        "expected_label": "CONTRADICTED",
        "evidence_id": "EVD_003",
        "difficulty": "easy",
        "reason": "Evidence states stack is LIFO, directly contradicting the FIFO claim."
    },
    {
        "benchmark_id": "BMK_014",
        "topic_id": "TOPIC_008",
        "claim": "A queue pops the most recently inserted item first.",
        "expected_label": "CONTRADICTED",
        "evidence_id": "EVD_004",
        "difficulty": "easy",
        "reason": "Popping most recently inserted item is LIFO, contradicting queue FIFO behavior in evidence."
    },
    {
        "benchmark_id": "BMK_015",
        "topic_id": "TOPIC_003",
        "claim": "Binary search algorithm works efficiently on unsorted random arrays.",
        "expected_label": "CONTRADICTED",
        "evidence_id": "EVD_005",
        "difficulty": "medium",
        "reason": "Evidence explicitly specifies binary search requires a sorted array."
    },
    {
        "benchmark_id": "BMK_016",
        "topic_id": "TOPIC_001",
        "claim": "Array elements are scattered randomly across disconnected heap addresses.",
        "expected_label": "CONTRADICTED",
        "evidence_id": "EVD_001",
        "difficulty": "easy",
        "reason": "Evidence specifies array memory is stored contiguously, contradicting disconnected random storage."
    },
    {
        "benchmark_id": "BMK_017",
        "topic_id": "TOPIC_005",
        "claim": "Hash table lookups take O(n^2) average time in standard hash maps.",
        "expected_label": "CONTRADICTED",
        "evidence_id": "EVD_007",
        "difficulty": "medium",
        "reason": "Evidence states average time complexity is O(1), contradicting O(n^2)."
    },
    {
        "benchmark_id": "BMK_018",
        "topic_id": "TOPIC_004",
        "claim": "MergeSort has an average time complexity of O(1) constant time.",
        "expected_label": "CONTRADICTED",
        "evidence_id": "EVD_008",
        "difficulty": "medium",
        "reason": "Evidence states MergeSort complexity is O(n log n), contradicting O(1)."
    },
    {
        "benchmark_id": "BMK_019",
        "topic_id": "TOPIC_010",
        "claim": "In a BST, left child nodes always hold values larger than the root parent node.",
        "expected_label": "CONTRADICTED",
        "evidence_id": "EVD_009",
        "difficulty": "medium",
        "reason": "Evidence specifies left child keys are smaller than root key."
    },
    {
        "benchmark_id": "BMK_020",
        "topic_id": "TOPIC_011",
        "claim": "Breadth-First Search (BFS) uses a LIFO stack for level order traversal.",
        "expected_label": "CONTRADICTED",
        "evidence_id": "EVD_012",
        "difficulty": "hard",
        "reason": "Evidence specifies BFS uses a FIFO queue, contradicting LIFO stack usage."
    },

    # --- PARTIALLY_SUPPORTED CATEGORY ---
    {
        "benchmark_id": "BMK_021",
        "topic_id": "TOPIC_005",
        "claim": "Hash tables guarantee O(1) lookup time under all circumstances without exception.",
        "expected_label": "PARTIALLY_SUPPORTED",
        "evidence_id": "EVD_007",
        "difficulty": "hard",
        "reason": "Evidence supports O(1) for average cases, but notes worst-case degrades to O(n) under collisions."
    },
    {
        "benchmark_id": "BMK_022",
        "topic_id": "TOPIC_001",
        "claim": "Arrays allow constant time access and instant O(1) insertion at any position.",
        "expected_label": "PARTIALLY_SUPPORTED",
        "evidence_id": "EVD_002",
        "difficulty": "medium",
        "reason": "Evidence supports O(1) index access, but arbitrary insertion requires O(n) element shifting."
    },
    {
        "benchmark_id": "BMK_023",
        "topic_id": "TOPIC_006",
        "claim": "Linked lists consist of pointer nodes and provide O(1) access to any element by index.",
        "expected_label": "PARTIALLY_SUPPORTED",
        "evidence_id": "EVD_006",
        "difficulty": "hard",
        "reason": "Evidence supports pointer node structure, but indexed access requires sequential traversal O(n)."
    },
    {
        "benchmark_id": "BMK_024",
        "topic_id": "TOPIC_010",
        "claim": "Binary search trees organize keys hierarchically and guarantee O(log n) tree height.",
        "expected_label": "PARTIALLY_SUPPORTED",
        "evidence_id": "EVD_009",
        "difficulty": "hard",
        "reason": "Evidence supports key ordering hierarchy, but un-balanced BSTs can degenerate to height O(n)."
    },
    {
        "benchmark_id": "BMK_025",
        "topic_id": "TOPIC_012",
        "claim": "Dynamic programming breaks problems into subproblems and always uses recursive memoization.",
        "expected_label": "PARTIALLY_SUPPORTED",
        "evidence_id": "EVD_010",
        "difficulty": "medium",
        "reason": "Evidence supports subproblem decomposition, but DP can also be implemented via iterative tabulation."
    },

    # --- INSUFFICIENT_EVIDENCE CATEGORY ---
    {
        "benchmark_id": "BMK_026",
        "topic_id": "TOPIC_001",
        "claim": "Quantum arrays execute matrix multiplication in sub-nanosecond speeds.",
        "expected_label": "INSUFFICIENT_EVIDENCE",
        "evidence_id": "EVD_001",
        "difficulty": "hard",
        "reason": "Evidence covers classical contiguous array memory storage, containing no quantum speed claim details."
    },
    {
        "benchmark_id": "BMK_027",
        "topic_id": "TOPIC_007",
        "claim": "Stack data structures were invented by Alan Turing in 1946 in Cambridge.",
        "expected_label": "INSUFFICIENT_EVIDENCE",
        "evidence_id": "EVD_003",
        "difficulty": "medium",
        "reason": "Evidence defines functional LIFO stack mechanics, without mentioning historical inventor facts."
    },
    {
        "benchmark_id": "BMK_028",
        "topic_id": "TOPIC_004",
        "claim": "MergeSort is the default sorting algorithm used in all banking software hardware.",
        "expected_label": "INSUFFICIENT_EVIDENCE",
        "evidence_id": "EVD_008",
        "difficulty": "medium",
        "reason": "Evidence discusses divide-and-conquer complexity, not industry domain deployment facts."
    },
    {
        "benchmark_id": "BMK_029",
        "topic_id": "TOPIC_011",
        "claim": "Graph traversals consume 40% less battery power on mobile GPU hardware.",
        "expected_label": "INSUFFICIENT_EVIDENCE",
        "evidence_id": "EVD_012",
        "difficulty": "hard",
        "reason": "Evidence describes BFS queue traversal mechanics, providing no hardware power metrics."
    },
    {
        "benchmark_id": "BMK_030",
        "topic_id": "TOPIC_002",
        "claim": "Strings encoded in UTF-32 compress 80% better than UTF-8 in database storage.",
        "expected_label": "INSUFFICIENT_EVIDENCE",
        "evidence_id": "EVD_014",
        "difficulty": "hard",
        "reason": "Evidence discusses Python string immutability, not UTF database compression rates."
    }
]


def write_csv(filename, fieldnames, rows):
    filepath = os.path.join(DATASETS_DIR, filename)
    with open(filepath, mode="w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)
    print(f"Generated {filename} with {len(rows)} records.")


if __name__ == "__main__":
    write_csv("topics.csv", ["topic_id", "topic_name", "subject", "description", "difficulty", "prerequisite_topic_ids"], topics)
    write_csv("students.csv", ["student_id", "name", "course", "semester", "overall_score", "learning_preference", "time_available_minutes", "programming_experience", "synthetic"], students)
    write_csv("student_topic_performance.csv", ["student_id", "topic_id", "assessment_score", "mastery_level", "questions_attempted", "questions_correct"], student_performances)
    write_csv("learning_content.csv", ["content_id", "title", "topic_id", "content_type", "difficulty", "estimated_minutes", "description", "learning_objective", "source_type", "source_name", "source_url", "synthetic"], learning_content)
    write_csv("evidence.csv", ["evidence_id", "topic_id", "claim", "evidence_text", "source_name", "source_url", "source_type", "source_authority", "retrieved_or_accessed_date", "synthetic"], evidence_records)
    write_csv("verification_benchmark.csv", ["benchmark_id", "topic_id", "claim", "expected_label", "evidence_id", "difficulty", "reason"], verification_benchmarks)
