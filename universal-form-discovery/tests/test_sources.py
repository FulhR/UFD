import unittest
from tools.ufd_sources import PROVIDERS
class Tests(unittest.TestCase):
 def test_six_providers(self):self.assertEqual(len(PROVIDERS),6)
if __name__=='__main__':unittest.main()
