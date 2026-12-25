import unittest
from placement import split
from companion import dock_frame

class LayoutTests(unittest.TestCase):
    def test_macbook(self):
        screens=[(0,70,1512,809)]
        left,right=split((225,124,1012,742),screens)
        self.assertEqual(left,(0,70,1074,809))
        self.assertEqual(right,(1074,70,438,809))
        self.assertEqual(dock_frame((0,71,1074,808),screens,height=808),(1074,71,438,808))

    def test_secondary_display(self):
        screens=[(0,70,1512,809),(-1280,0,1280,720)]
        left,right=split((-1200,20,900,670),screens)
        self.assertEqual(left[0],-1280)
        self.assertEqual(left[0]+left[2],right[0])
        self.assertEqual(right[0]+right[2],0)

    def test_small_display(self):
        self.assertIsNone(split((0,0,960,650),[(0,0,960,650)]))

if __name__=='__main__':unittest.main()
