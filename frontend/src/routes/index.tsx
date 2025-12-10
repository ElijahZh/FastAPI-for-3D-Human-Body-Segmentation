import { Box, Container, Text } from "@chakra-ui/react"
import { createFileRoute, Outlet, redirect } from "@tanstack/react-router"

import { Flex } from "@chakra-ui/react";
import Navbar from "@/components/Common/Navbar";
import NavbarLogin from "@/components/Common/NavbarLogin"
import Sidebar from "@/components/Common/Sidebar";
// import {useAuth} from "@/hooks/useAuth"
import { isLoggedIn } from "@/hooks/useAuth"
import AddItem from "@/components/Items/AddItem";


export const Route = createFileRoute("/")({
  component: Dashboard,
  beforeLoad: async () => {
    if (isLoggedIn()) {
      throw redirect({
        to: "/old_index",
      })
    }
  }
})

function Dashboard() {
  return (
    <>
      <Flex direction="column" h="100vh">
        {/* <Navbar /> */}
        <NavbarLogin />
        <Flex flex="1" overflow="hidden">
          <Sidebar />
          <Flex flex="1" direction="column" p={4} overflowY="auto">
            <Box pt={12} m={4}>
              <Text fontSize="2xl" truncate maxW="sm">
                Hi, Upload Files to Try Out 👋🏼
              </Text>
            </Box>
            <AddItem />
            <Outlet />
          </Flex>
        </Flex>
      </Flex>

      {/* <Container maxW="full">
        <Box pt={12} m={4}>
          <Text fontSize="2xl" truncate maxW="sm">
            Hi, Upload Files to Try Out 👋🏼
          </Text>
        </Box>
      </Container> */}
    </>
  );
}
