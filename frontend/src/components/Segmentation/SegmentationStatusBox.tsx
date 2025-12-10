import { Flex, DataList, useBreakpointValue} from "@chakra-ui/react";

type SegmentationStatusProps = {
    data: Array<{ file: string; status: string }>;
  };

const SegmentationStatusBox: React.FC<SegmentationStatusProps> = ({data}) => {
    const display = useBreakpointValue({ base: "none", md: "flex" });
    return (
      <Flex
        display={display}
        justify="space-between"
        position="sticky"
        color="white"
        align="center"
        p={4}
        background="gray.800"
        borderRadius="md"
      >
        <DataList.Root>
          {data && data.length > 0 ? (
            data.map((item) => (
              <DataList.Item key={item.file}>
                <DataList.ItemLabel>{item.file}</DataList.ItemLabel>
                <DataList.ItemValue>{item.status}</DataList.ItemValue>
              </DataList.Item>
            ))
          ) : (
            <DataList.Item>
              <DataList.ItemLabel>No files found</DataList.ItemLabel>
              <DataList.ItemValue>-</DataList.ItemValue>
            </DataList.Item>
          )}
        </DataList.Root>
      </Flex>
    );
}

export default SegmentationStatusBox