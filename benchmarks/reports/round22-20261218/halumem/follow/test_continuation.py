"""No benchmark material required."""
from unittest import TestCase, main
from continuation import Continuation, line
from align import positions


class TestContinuation(TestCase):
    def setUp(self):
        self.dates=["2024/03/12 (Tue) 10:10","2024/03/15 (Fri) 09:42"]
        self.rows=[
            [{"role":"user","content":"I keep my books in the red locker."},
             {"role":"assistant","content":"I can remember that."}],
            [{"role":"user","content":"I moved my library books to the teal locker. 📚"},
             {"role":"assistant","content":"An unsolicited idea."}]]
        self.q="Where are the library books?"
        self.base=[line([self.dates[0], *[(r["role"],r["content"]) for r in self.rows[0]]])]
        self.c=Continuation(self.dates,self.rows)

    def test_extend_and_retain(self):
        result=self.c.extend(self.q,self.base)
        self.assertEqual(result,[*self.base,line([self.dates[1],["user",self.rows[1][0]["content"]]])])
        self.assertEqual(self.c.extend(self.q,result),result)
        self.assertNotIn("unsolicited","".join(result))

    def test_exact_boundary(self):
        full=self.c.extend(self.q,self.base)
        need=len(full[1].encode())+1
        self.assertEqual(self.c.extend(self.q,self.base,need),full)
        for budget in (0,1,need-1):
            self.assertEqual(self.c.extend(self.q,self.base,budget),self.base)
        with self.assertRaises(ValueError):
            self.c.extend(self.q,self.base,-1)

    def test_integrity(self):
        with self.assertRaises(ValueError):
            self.c.extend(self.q,[self.base[0].replace("red","white")])
        with self.assertRaises(ValueError):
            Continuation([self.dates[0]]*2,self.rows)

    def test_empty_and_unrelated(self):
        self.assertEqual(self.c.extend(self.q,[]),[])
        self.assertEqual(self.c.extend("paleontology",self.base),self.base)

    def test_ambiguity(self):
        self.assertEqual(positions(["red","red"],["red","red"]),[(0,0),(1,1)])
        self.assertEqual(positions(["red","blue"],["red","red","blue"]),[(0,1),(2,2)])


if __name__=="__main__":
    main()
