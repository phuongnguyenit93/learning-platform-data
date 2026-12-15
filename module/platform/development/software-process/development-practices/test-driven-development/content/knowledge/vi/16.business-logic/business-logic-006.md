# Phát triển bộ phân tích hoặc chuyển đổi dữ liệu bằng ví dụ nhỏ

Trong chương **Logic nghiệp vụ** của module **SOFTWARE_PROCESS_DEVELOPMENT_PRACTICES_TEST_DRIVEN_DEVELOPMENT**, một bộ phân tích (parser) chuyển dữ liệu đầu vào thành cấu trúc mà chương trình có thể xử lý; một bộ chuyển đổi (transformer) biến cấu trúc đó thành dạng chuẩn hoặc mô hình phù hợp với nghiệp vụ. Đây là những thành phần thích hợp để thực hành Test-Driven Development (TDD), vì ta có thể mô tả từng quy tắc bằng ví dụ nhỏ, chạy kiểm thử nhanh và mở rộng dần khi phát hiện trường hợp mới.

Bài học sử dụng một định dạng dòng sản phẩm đơn giản để nhập dữ liệu kho. Mỗi dòng có mã sản phẩm, số lượng và đơn giá. Ta sẽ phát triển parser theo chu trình Red–Green–Refactor, kiểm tra dữ liệu hợp lệ và không hợp lệ, rồi thêm transformer chuẩn hóa mã sản phẩm. Ví dụ dùng Java và JUnit 5; các nguyên tắc tương tự áp dụng cho parser và transformer trong ngôn ngữ khác.

## Xác định định dạng trước khi viết kiểm thử

Trước tiên, cần mô tả chính xác dữ liệu đầu vào và quy tắc nghiệp vụ. Trong ví dụ này, một dòng có dạng:

~~~text
sku,quantity,unitPrice
~~~

Ví dụ cụ thể:

~~~text
SKU-01,2,15000
~~~

Quy tắc được thống nhất:

- Dòng có đúng ba trường, phân tách bằng dấu phẩy.
- **sku** là mã sản phẩm không rỗng. Khoảng trắng ở đầu và cuối trường được loại bỏ.
- **quantity** là số nguyên dương.
- **unitPrice** là số nguyên không âm, tính theo đơn vị tiền nhỏ nhất mà hệ thống sử dụng.
- Khoảng trắng quanh mỗi trường được bỏ trước khi chuyển đổi.
- Dòng thiếu trường, thừa trường, trường bắt buộc rỗng hoặc số không đúng định dạng phải bị từ chối.
- Định dạng ví dụ này không hỗ trợ dấu phẩy nằm bên trong trường được đặt trong dấu nháy. Nếu dữ liệu thực tế cần quy tắc CSV đầy đủ, nên dùng thư viện CSV chuyên dụng thay vì tự mở rộng parser đơn giản.

Việc chốt grammar giúp kiểm thử có expected rõ ràng. Nếu yêu cầu chưa xác định khoảng trắng, số âm, số 0 hoặc số trường, hãy làm rõ trước khi biến cách hiểu tạm thời thành hợp đồng.

## Bắt đầu bằng một ví dụ hợp lệ

Ta muốn parser chuyển dòng **SKU-01,2,15000** thành một đối tượng có cấu trúc:

~~~java
record ProductRow(String sku, int quantity, long unitPrice) {}
~~~

Viết kiểm thử đầu tiên bằng JUnit 5:

~~~java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class ProductRowParserTest {
    @Test
    void parsesOneProductRow() {
        ProductRowParser parser = new ProductRowParser();

        ProductRow result = parser.parse("SKU-01,2,15000");

        assertEquals(
            new ProductRow("SKU-01", 2, 15_000),
            result
        );
    }
}
~~~

Ở trạng thái đầu tiên, lớp **ProductRowParser** hoặc phương thức **parse** chưa tồn tại, nên mã có thể chưa biên dịch. Đây là phản hồi về API đang được phác thảo; nó chưa phải thất bại assertion. Tạo lớp và chữ ký phương thức tối thiểu để kiểm thử biên dịch và được JUnit phát hiện.

Một cách cài đặt tạm thời trả về đúng kết quả cố định có thể làm ví dụ đầu tiên xanh:

~~~java
final class ProductRowParser {
    ProductRow parse(String input) {
        return new ProductRow("SKU-01", 2, 15_000);
    }
}
~~~

Đây chỉ là bước thử nghiệm để thấy giới hạn của một ví dụ đơn lẻ. Mã đang khớp đúng dữ liệu đã viết trong test, chưa phân tích đầu vào thực tế.

## Thêm ví dụ thứ hai để loại bỏ lời giải quá cụ thể

Thêm một dòng khác với mã, số lượng và đơn giá khác nhau:

~~~java
@Test
void parsesAnotherProductRow() {
    ProductRowParser parser = new ProductRowParser();

    ProductRow result = parser.parse("SKU-02,5,3200");

    assertEquals(
        new ProductRow("SKU-02", 5, 3_200),
        result
    );
}
~~~

Kiểm thử mới thất bại với cách cài đặt trả về cố định. Nó chứng minh parser cần đọc các trường từ đầu vào. Bây giờ có thể triển khai bước tách trường:

~~~java
final class ProductRowParser {
    ProductRow parse(String input) {
        String[] columns = input.split(",", -1);

        return new ProductRow(
            columns[0],
            Integer.parseInt(columns[1]),
            Long.parseLong(columns[2])
        );
    }
}
~~~

Tham số **-1** trong **split** giữ lại trường rỗng ở cuối chuỗi, giúp phát hiện dữ liệu thiếu như **SKU-01,2,**. Chạy lại hai kiểm thử. Cả hai phải xanh nếu các trường đều đúng định dạng.

Đây là bước tổng quát hóa có căn cứ: ví dụ thứ hai loại bỏ cách trả về một đối tượng cố định và dẫn đến thao tác phân tích các trường. Chưa cần thêm framework hoặc parser tổng quát cho mọi định dạng.

## Bổ sung khoảng trắng và trường hợp biên

Dữ liệu nhập từ tệp hoặc người dùng thường có khoảng trắng thừa. Theo grammar đã thống nhất, parser phải bỏ khoảng trắng quanh từng trường.

Viết kiểm thử:

~~~java
@Test
void trimsWhitespaceAroundFields() {
    ProductRowParser parser = new ProductRowParser();

    ProductRow result = parser.parse("  SKU-03 , 3 , 2500  ");

    assertEquals(
        new ProductRow("SKU-03", 3, 2_500),
        result
    );
}
~~~

Kiểm thử này thất bại nếu parser trả về nguyên chuỗi có khoảng trắng. Cập nhật phần xử lý:

~~~java
String sku = columns[0].trim();
String quantityText = columns[1].trim();
String unitPriceText = columns[2].trim();
~~~

Sau đó chuyển đổi **quantityText** và **unitPriceText** thay vì dùng trực tiếp các phần tử trong mảng.

Tiếp tục xem xét các trường hợp sát biên:

- Mã sản phẩm rỗng sau khi trim.
- Số lượng bằng 0.
- Số lượng âm.
- Đơn giá bằng 0.
- Đơn giá âm.
- Dòng chỉ có một hoặc hai trường.
- Dòng có hơn ba trường.
- Trường số rỗng hoặc chứa ký tự không phải số.
- Số vượt phạm vi của kiểu **int** hoặc **long**.

Không cần viết tất cả trong một phương thức kiểm thử lớn. Mỗi nhóm có thể có một kiểm thử tham số hoặc các phương thức riêng với tên diễn đạt hành vi.

## Kiểm tra dữ liệu không hợp lệ bằng JUnit 5

Có thể dùng **@ParameterizedTest** để kiểm tra nhiều dòng sai có cùng kết quả mong đợi:

~~~java
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.ValueSource;

import static org.junit.jupiter.api.Assertions.assertThrows;

class ProductRowParserInvalidInputTest {
    private final ProductRowParser parser = new ProductRowParser();

    @ParameterizedTest
    @ValueSource(strings = {
        "SKU-01,2",
        "SKU-01,2,15000,extra",
        ",2,15000",
        "SKU-01,0,15000",
        "SKU-01,-1,15000",
        "SKU-01,two,15000",
        "SKU-01,2,-1",
        "SKU-01,2,not-a-price"
    })
    void rejectsInvalidRows(String input) {
        assertThrows(
            IllegalArgumentException.class,
            () -> parser.parse(input)
        );
    }
}
~~~

Kiểm thử riêng cho chuỗi rỗng hoặc **null** nếu hợp đồng yêu cầu từ chối:

~~~java
@Test
void rejectsNullInput() {
    ProductRowParser parser = new ProductRowParser();

    assertThrows(
        IllegalArgumentException.class,
        () -> parser.parse(null)
    );
}
~~~

**NumberFormatException** là một lớp con của **IllegalArgumentException**. Tuy nhiên, nếu API muốn cung cấp thông báo nhất quán, parser có thể bắt lỗi chuyển đổi và ném **IllegalArgumentException** với ngữ cảnh trường bị sai. Không nên bắt mọi **Exception** rồi bỏ qua, vì như vậy lỗi lập trình hoặc lỗi ngoài dự kiến có thể bị che giấu.

## Hoàn thiện parser bằng các bước nhỏ

Một triển khai đầy đủ theo grammar đã nêu có thể như sau:

~~~java
final class ProductRowParser {
    ProductRow parse(String input) {
        if (input == null) {
            throw new IllegalArgumentException("row is required");
        }

        String[] columns = input.split(",", -1);
        if (columns.length != 3) {
            throw new IllegalArgumentException(
                "row must contain exactly three fields"
            );
        }

        String sku = columns[0].trim();
        if (sku.isEmpty()) {
            throw new IllegalArgumentException("sku is required");
        }

        int quantity = parseInteger(columns[1].trim(), "quantity");
        if (quantity <= 0) {
            throw new IllegalArgumentException(
                "quantity must be positive"
            );
        }

        long unitPrice = parseLong(columns[2].trim(), "unitPrice");
        if (unitPrice < 0) {
            throw new IllegalArgumentException(
                "unitPrice must be non-negative"
            );
        }

        return new ProductRow(sku, quantity, unitPrice);
    }

    private int parseInteger(String value, String fieldName) {
        try {
            return Integer.parseInt(value);
        } catch (NumberFormatException error) {
            throw new IllegalArgumentException(
                fieldName + " must be an integer",
                error
            );
        }
    }

    private long parseLong(String value, String fieldName) {
        try {
            return Long.parseLong(value);
        } catch (NumberFormatException error) {
            throw new IllegalArgumentException(
                fieldName + " must be an integer",
                error
            );
        }
    }
}
~~~

Trong quá trình TDD, không cần viết toàn bộ triển khai này ngay sau kiểm thử đầu tiên. Hãy thêm từng phần khi có kiểm thử tương ứng:

1. Đọc một dòng hợp lệ.
2. Đọc dòng thứ hai với dữ liệu khác.
3. Loại bỏ khoảng trắng quanh trường.
4. Từ chối sai số lượng trường.
5. Từ chối mã sản phẩm rỗng.
6. Từ chối số lượng không phải số nguyên hoặc không dương.
7. Từ chối đơn giá không phải số nguyên hoặc âm.
8. Từ chối đầu vào **null**.

Sau mỗi bước, chạy kiểm thử mới để xác nhận Red có nguyên nhân liên quan đến hành vi. Viết lượng mã nhỏ nhất để đạt Green, rồi chạy lại cả nhóm kiểm thử trước đó.

## Dùng kiểm thử tham số cho các dòng hợp lệ

Các ví dụ hợp lệ có thể được gom lại bằng **@CsvSource**:

~~~java
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;

import static org.junit.jupiter.api.Assertions.assertEquals;

class ProductRowParserValidInputTest {
    private final ProductRowParser parser = new ProductRowParser();

    @ParameterizedTest
    @CsvSource({
        "'SKU-01,2,15000', SKU-01, 2, 15000",
        "'SKU-02,1,0', SKU-02, 1, 0",
        "'SKU-03,100,999999', SKU-03, 100, 999999"
    })
    void parsesValidRows(
        String input,
        String expectedSku,
        int expectedQuantity,
        long expectedUnitPrice
    ) {
        assertEquals(
            new ProductRow(
                expectedSku,
                expectedQuantity,
                expectedUnitPrice
            ),
            parser.parse(input)
        );
    }
}
~~~

Mỗi hàng là một ví dụ độc lập. Chọn dữ liệu để kiểm tra các vùng có ý nghĩa: số lượng tối thiểu hợp lệ, đơn giá bằng 0 và giá trị lớn hơn. Không dùng một danh sách dài các số tương tự nếu chúng không kiểm tra thêm quy tắc nào.

Với dữ liệu có nhiều cấu trúc lồng nhau, có thể tạo object expected bằng factory hoặc builder. Hãy bảo đảm expected được xác định độc lập với parser đang kiểm tra; nếu gọi parser để tạo expected thì cùng một lỗi có thể xuất hiện ở cả hai phía.

## Thêm bước chuyển đổi dữ liệu sau khi phân tích

Parser chuyển chuỗi thành cấu trúc có kiểu. Một transformer có thể tiếp tục chuẩn hóa dữ liệu trước khi đưa vào miền nghiệp vụ. Ví dụ, quy ước của hệ thống yêu cầu mã sản phẩm được lưu bằng chữ hoa, bất kể người nhập dùng chữ hoa hay chữ thường.

Tạo kiểu dữ liệu đích:

~~~java
record InventoryItem(
    String sku,
    int quantity,
    long unitPrice
) {}
~~~

Viết kiểm thử cho transformer:

~~~java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class ProductRowTransformerTest {
    @Test
    void normalizesSkuToUppercase() {
        ProductRowTransformer transformer = new ProductRowTransformer();

        InventoryItem result = transformer.transform(
            new ProductRow("sku-04", 3, 2_500)
        );

        assertEquals(
            new InventoryItem("SKU-04", 3, 2_500),
            result
        );
    }
}
~~~

Triển khai phép chuyển đổi:

~~~java
import java.util.Locale;

final class ProductRowTransformer {
    InventoryItem transform(ProductRow row) {
        return new InventoryItem(
            row.sku().toUpperCase(Locale.ROOT),
            row.quantity(),
            row.unitPrice()
        );
    }
}
~~~

Dùng **Locale.ROOT** để phép chuyển chữ hoa không phụ thuộc locale của máy chạy kiểm thử. Nếu quy tắc mã sản phẩm có bảng ký tự hoặc quy ước chuẩn hóa riêng, hãy thể hiện chúng bằng các ví dụ bổ sung thay vì giả định mọi chuỗi đều có thể chuyển đổi theo cùng một cách.

Parser và transformer có trách nhiệm khác nhau:

- Parser kiểm tra cấu trúc đầu vào và chuyển các trường thành kiểu dữ liệu phù hợp.
- Transformer áp dụng quy tắc chuẩn hóa hoặc ánh xạ sang mô hình đích.
- Thành phần lưu trữ hoặc dịch vụ nhập dữ liệu điều phối các bước và xử lý phụ thuộc bên ngoài.

Tách trách nhiệm giúp kiểm thử từng quy tắc nhanh hơn và xác định rõ lỗi nằm ở định dạng đầu vào hay ở quy tắc chuyển đổi.

## Kết hợp parser thật với fake ở ranh giới lưu trữ

Nếu dữ liệu sau khi chuyển đổi cần được lưu vào repository, parser và transformer có thể dùng thật trong unit test. Repository là ranh giới I/O nên có thể thay bằng fake để kiểm soát dữ liệu được lưu.

Ví dụ giao diện và dịch vụ:

~~~java
interface InventoryRepository {
    void save(InventoryItem item);
}

final class ProductImportService {
    private final ProductRowParser parser;
    private final ProductRowTransformer transformer;
    private final InventoryRepository repository;

    ProductImportService(
        ProductRowParser parser,
        ProductRowTransformer transformer,
        InventoryRepository repository
    ) {
        this.parser = parser;
        this.transformer = transformer;
        this.repository = repository;
    }

    void importRow(String input) {
        ProductRow row = parser.parse(input);
        InventoryItem item = transformer.transform(row);
        repository.save(item);
    }
}
~~~

Fake repository trong kiểm thử:

~~~java
import java.util.ArrayList;
import java.util.List;

final class InMemoryInventoryRepository implements InventoryRepository {
    private final List<InventoryItem> savedItems = new ArrayList<>();

    @Override
    public void save(InventoryItem item) {
        savedItems.add(item);
    }

    List<InventoryItem> savedItems() {
        return List.copyOf(savedItems);
    }
}
~~~

Kiểm thử luồng nhập dữ liệu:

~~~java
import java.util.List;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class ProductImportServiceTest {
    @Test
    void parsesTransformsAndStoresProductRow() {
        InMemoryInventoryRepository repository =
            new InMemoryInventoryRepository();
        ProductImportService service = new ProductImportService(
            new ProductRowParser(),
            new ProductRowTransformer(),
            repository
        );

        service.importRow(" sku-05 , 2 , 15000 ");

        assertEquals(
            List.of(new InventoryItem("SKU-05", 2, 15_000)),
            repository.savedItems()
        );
    }
}
~~~

Parser và transformer thật chạy trong kiểm thử. Fake chỉ thay repository để không cần cơ sở dữ liệu. Cách kết hợp này xác nhận đường đi từ chuỗi đầu vào đến dữ liệu đã chuẩn hóa và được chuyển cho nơi lưu trữ.

Có thể thêm kiểm thử xác nhận dòng sai không được lưu:

~~~java
import static org.junit.jupiter.api.Assertions.assertThrows;

@Test
void invalidRowIsNotStored() {
    InMemoryInventoryRepository repository =
        new InMemoryInventoryRepository();
    ProductImportService service = new ProductImportService(
        new ProductRowParser(),
        new ProductRowTransformer(),
        repository
    );

    assertThrows(
        IllegalArgumentException.class,
        () -> service.importRow("SKU-05,zero,15000")
    );

    assertEquals(List.of(), repository.savedItems());
}
~~~

Nếu cần kiểm tra SQL, transaction hoặc mapping của repository thật, hãy bổ sung integration test với database thử nghiệm. Fake repository không chứng minh các chi tiết tích hợp đó hoạt động đúng.

## Làm rõ lỗi và giữ hợp đồng ổn định

Parser cần báo lỗi đủ rõ để người gọi biết trường nào không hợp lệ. Có thể dùng ngoại lệ có thông điệp cụ thể hoặc một kiểu kết quả lỗi có cấu trúc nếu ứng dụng cần thu thập nhiều lỗi trong cùng một lần nhập.

| Tình huống | Phản hồi phù hợp |
|---|---|
| Thiếu trường hoặc thừa trường | Lỗi cấu trúc dòng |
| SKU rỗng | Lỗi xác thực trường SKU |
| Quantity không phải số nguyên | Lỗi chuyển đổi quantity |
| Quantity bằng 0 hoặc âm | Lỗi quy tắc nghiệp vụ quantity |
| Unit price không phải số nguyên | Lỗi chuyển đổi unitPrice |
| Unit price âm | Lỗi quy tắc nghiệp vụ unitPrice |
| Dữ liệu hợp lệ | Trả về ProductRow |

Không nên phụ thuộc vào toàn bộ văn bản ngoại lệ của thư viện chuẩn nếu thông điệp đó không phải hợp đồng công khai. Có thể kiểm tra loại ngoại lệ hoặc mã lỗi ổn định; kiểm tra thông điệp do ứng dụng định nghĩa khi nội dung đó hữu ích cho caller.

Nếu hệ thống cần nhập một tệp có hàng nghìn dòng, quyết định xử lý lỗi ở cấp dòng hay từ chối toàn bộ tệp phải được quy định riêng. Một parser đơn dòng nên tập trung phân tích một dòng. Dịch vụ nhập tệp có thể quyết định tiếp tục, gom lỗi theo số dòng hoặc dừng giao dịch dựa trên yêu cầu nghiệp vụ.

## Những trường hợp dễ bị bỏ sót

Khi phát triển parser hoặc transformer, ngoài luồng hợp lệ phổ biến, hãy cân nhắc:

- Chuỗi rỗng và chuỗi chỉ chứa khoảng trắng.
- Trường rỗng ở đầu, giữa hoặc cuối dòng.
- Dấu phân tách thừa.
- Khoảng trắng quanh từng trường.
- Số âm, số 0 và số vượt giới hạn kiểu.
- Ký tự Unicode hoặc mã sản phẩm có dấu gạch nối.
- Locale ảnh hưởng đến chuyển đổi chữ hoa/thường hoặc định dạng số.
- Dữ liệu trùng lặp và quy tắc xử lý khi nhập lại.
- Thứ tự dòng có phải được giữ nguyên không.
- Một dòng lỗi có làm thay đổi dữ liệu đã lưu hay không.

Chỉ đưa vào hợp đồng những quy tắc được yêu cầu. Nếu định dạng cho phép dấu phẩy trong trường có dấu nháy, parser **split** đơn giản không còn đủ; hãy chọn thư viện CSV và viết kiểm thử theo grammar thực tế. Không nên âm thầm mở rộng parser thủ công bằng các điều kiện đặc biệt rời rạc.

## Quy trình TDD cho parser và transformer

Có thể áp dụng nhịp sau cho mỗi quy tắc:

1. **Viết một ví dụ nhỏ:** chọn một dòng đầu vào và cấu trúc hoặc kết quả mong đợi.
2. **Chạy để thấy Red:** xác nhận kiểm thử được phát hiện; nếu chưa có API, tạo khai báo tối thiểu để mã biên dịch.
3. **Đọc nguyên nhân:** phân biệt lỗi biên dịch, lỗi chuyển đổi, lỗi xác thực và assertion failure.
4. **Viết mã tối thiểu:** chỉ thêm thao tác cần thiết để ví dụ mới thành công.
5. **Thêm ví dụ phân biệt:** chọn đầu vào khác có thể làm lộ lời giải quá cụ thể hoặc điều kiện bị bỏ sót.
6. **Refactor:** tách thao tác chuyển đổi, đặt tên rõ ràng và gom quy tắc xác thực khi bộ kiểm thử đang xanh.
7. **Chạy lại toàn bộ kiểm thử liên quan:** bảo đảm các ví dụ cũ vẫn đúng.
8. **Cập nhật danh sách kiểm thử:** ghi nhận quy tắc đã xác nhận và trường hợp cần làm rõ.

Không cần tạo toàn bộ parser, transformer và repository trước khi có kiểm thử. Mỗi ví dụ mới cung cấp thông tin để thiết kế vừa đủ. Nếu một ca thất bại vì dữ liệu expected sai hoặc grammar chưa thống nhất, hãy làm rõ yêu cầu trước khi thay đổi mã.

## Danh sách rà soát trước khi hoàn tất

- Grammar đầu vào được mô tả rõ và không mâu thuẫn.
- Có ví dụ hợp lệ với dữ liệu khác nhau để tránh lời giải cố định.
- Khoảng trắng, số lượng trường và kiểu dữ liệu được kiểm tra.
- Trường bắt buộc rỗng, số sai định dạng và giá trị ngoài miền được từ chối.
- Quy tắc chuyển đổi được kiểm tra độc lập với parsing.
- Expected được xác định từ yêu cầu, không tính bằng chính mã đang kiểm tra.
- Parser và transformer không phụ thuộc I/O nếu không cần thiết.
- Repository hoặc dịch vụ ngoài được thay bằng test double ở unit test khi phù hợp.
- Có integration test riêng nếu cần xác nhận kết nối với hệ thống thật.
- Kiểm thử chạy độc lập, lặp lại và xác nhận đúng trạng thái sau lỗi.

Phát triển parser hoặc transformer bằng ví dụ nhỏ giúp quy tắc dữ liệu được làm rõ trước khi mã trở nên phức tạp. Bắt đầu với một dòng hợp lệ, thêm ví dụ khác để loại bỏ cách cài đặt quá cụ thể, rồi kiểm tra khoảng trắng, trường biên và dữ liệu sai. Khi parser, transformer và ranh giới lưu trữ có trách nhiệm riêng, vòng Red–Green–Refactor tạo phản hồi nhanh, dễ định vị lỗi và hỗ trợ thay đổi logic nghiệp vụ an toàn.
