# Duyệt Map qua keySet(), values() và entrySet()

Trong Java Collections Framework, Map lưu dữ liệu dưới dạng ánh xạ giữa khóa và giá trị. Map không triển khai Iterable trực tiếp, vì một ánh xạ có thể được nhìn theo ba cách: tập khóa, tập giá trị hoặc tập các cặp khóa-giá trị. Ba phương thức keySet(), values() và entrySet() cung cấp các view tương ứng để mã sử dụng duyệt bằng for-each hoặc Iterator.

Chọn đúng view giúp vòng lặp thể hiện rõ dữ liệu cần xử lý. Nếu chỉ cần khóa, duyệt keySet(). Nếu chỉ cần giá trị, duyệt values(). Nếu cần cả khóa và giá trị, duyệt entrySet() để nhận từng Map.Entry mà không phải tra cứu lại giá trị qua khóa.

## Vì sao Map cần các view để duyệt?

Một danh sách có thể trả từng phần tử theo một thứ tự tuyến tính. Map lại chứa các cặp khóa-giá trị và không định nghĩa một phương thức iterator() trực tiếp. Thay vào đó, nó cung cấp ba collection view:

- keySet() trả về một Set<K> chứa các khóa của map. Mỗi khóa xuất hiện một lần vì khóa trong map là duy nhất theo quy tắc bằng nhau của map.
- values() trả về một Collection<V> chứa các giá trị. Nhiều khóa có thể ánh xạ đến cùng một giá trị, vì vậy view này có thể chứa các giá trị trùng lặp.
- entrySet() trả về một Set<Map.Entry<K, V>> chứa các cặp khóa-giá trị. Mỗi entry cho phép đọc khóa và giá trị của một ánh xạ.

Ba view này là **view gắn với map**, không phải bản sao độc lập. Thay đổi map được phản ánh trong view; thao tác xóa phần tử được hỗ trợ trên view cũng xóa ánh xạ tương ứng khỏi map.

| Phương thức | Kiểu dữ liệu trả về | Dùng khi | Có thể có phần tử trùng? |
|---|---|---|---|
| keySet() | Set<K> | Chỉ cần khóa | Không có khóa trùng theo hợp đồng Map |
| values() | Collection<V> | Chỉ cần giá trị | Có |
| entrySet() | Set<Map.Entry<K, V>> | Cần cả khóa lẫn giá trị | Không có hai entry cùng khóa trong map |

Map không có iterator trực tiếp, nhưng mỗi view đều là một collection có thể duyệt. Vì thế, ta có thể viết:

~~~java
for (String key : map.keySet()) {
    System.out.println(key);
}
~~~

Hoặc lấy iterator tường minh:

~~~java
Iterator<Map.Entry<String, Integer>> iterator =
    map.entrySet().iterator();
~~~

## Duyệt khóa bằng keySet()

keySet() phù hợp khi thuật toán chỉ cần biết các khóa, chẳng hạn kiểm tra danh sách mã khách hàng, tạo báo cáo theo mã đơn hàng hoặc tìm các khóa thỏa điều kiện.

~~~java
Map<String, Integer> tonKho = new HashMap<>();
tonKho.put("SP-01", 12);
tonKho.put("SP-02", 5);
tonKho.put("SP-03", 20);

for (String maSanPham : tonKho.keySet()) {
    System.out.println(maSanPham);
}
~~~

Nếu cần cả giá trị tương ứng, có thể gọi map.get(key) bên trong vòng lặp, nhưng cách đó thực hiện thêm một lần tra cứu cho mỗi khóa. Khi thuật toán cần cả hai thành phần, entrySet() thường diễn đạt ý định tốt hơn và tránh bước tra cứu phụ.

Iterator của keySet() cũng có thể xóa ánh xạ hiện tại nếu implementation hỗ trợ remove():

~~~java
Iterator<String> keys = tonKho.keySet().iterator();

while (keys.hasNext()) {
    String key = keys.next();
    if (key.endsWith("02")) {
        keys.remove();
    }
}
~~~

Sau vòng lặp, ánh xạ có khóa SP-02 đã bị xóa khỏi tonKho. Thao tác remove() của iterator xóa phần tử vừa được next() trả về. Không gọi tonKho.remove(key) trực tiếp trong vòng lặp nếu iterator của map có chính sách fail-fast, vì việc sửa cấu trúc bên ngoài iterator có thể làm lượt duyệt mất hiệu lực.

## Duyệt giá trị bằng values()

values() phù hợp khi thuật toán chỉ cần dữ liệu được lưu, không cần biết khóa gắn với mỗi giá trị. Ví dụ, tính tổng số lượng tồn kho hoặc tìm giá trị lớn nhất:

~~~java
int tongSoLuong = 0;

for (Integer soLuong : tonKho.values()) {
    tongSoLuong += soLuong;
}

System.out.println("Tong ton kho: " + tongSoLuong);
~~~

Khác với keySet(), values() có thể trả về cùng một giá trị nhiều lần. Ví dụ, hai sản phẩm có thể cùng có số lượng tồn kho là 5. Điều này không phải dữ liệu trùng khóa: hai ánh xạ vẫn khác nhau vì khóa của chúng khác nhau.

Nếu xóa một phần tử qua iterator của values(), iterator xóa ánh xạ tương ứng với lần xuất hiện vừa trả về:

~~~java
Iterator<Integer> values = tonKho.values().iterator();

while (values.hasNext()) {
    Integer quantity = values.next();
    if (quantity == 0) {
        values.remove();
    }
}
~~~

Không nên dùng values() khi cần xác định khóa nào sở hữu giá trị. Một giá trị có thể thuộc về nhiều khóa; view values() không cung cấp khóa đi kèm. Trong trường hợp cần quyết định theo cả khóa và giá trị, hãy dùng entrySet().

## Duyệt cặp khóa-giá trị bằng entrySet()

entrySet() là lựa chọn phù hợp nhất khi xử lý mỗi ánh xạ như một đơn vị. Mỗi phần tử là Map.Entry<K, V>, cung cấp getKey() và getValue():

~~~java
for (Map.Entry<String, Integer> entry : tonKho.entrySet()) {
    String maSanPham = entry.getKey();
    Integer soLuong = entry.getValue();

    System.out.println(maSanPham + " -> " + soLuong);
}
~~~

So với duyệt keySet() rồi gọi map.get(key), entrySet() lấy khóa và giá trị từ cùng một entry. Điều này làm mã rõ ràng hơn khi cần in báo cáo, lọc ánh xạ theo cả hai thành phần hoặc chuyển dữ liệu sang một cấu trúc khác.

Một ví dụ thực tế là xóa các sản phẩm hết hàng:

~~~java
Iterator<Map.Entry<String, Integer>> entries =
    tonKho.entrySet().iterator();

while (entries.hasNext()) {
    Map.Entry<String, Integer> entry = entries.next();

    if (entry.getValue() == 0) {
        entries.remove();
    }
}
~~~

entrySet() cho phép thuật toán kiểm tra giá trị của entry và vẫn giữ được khóa tương ứng trong cùng một bước. Khi gọi entries.remove(), ánh xạ của entry vừa lấy bị xóa khỏi map.

Map.Entry có phương thức setValue() trên một số implementation để thay giá trị của ánh xạ hiện tại mà không cần tìm khóa lại. Tuy nhiên, thao tác này là tùy chọn theo hợp đồng Map.Entry; không nên giả định mọi entry đều hỗ trợ. Nếu sử dụng, hãy kiểm tra tài liệu của implementation cụ thể và không tiếp tục dùng một entry sau khi map đã bị sửa đổi cấu trúc theo cách không được hỗ trợ.

## Ví dụ tổng hợp: chọn view theo mục đích

Ví dụ dưới đây dùng LinkedHashMap để lưu thứ tự thêm vào, sau đó minh họa cả ba cách duyệt:

~~~java
import java.util.Iterator;
import java.util.LinkedHashMap;
import java.util.Map;

public class MapIterationDemo {
    public static void main(String[] args) {
        Map<String, Integer> tonKho = new LinkedHashMap<>();
        tonKho.put("SP-01", 12);
        tonKho.put("SP-02", 5);
        tonKho.put("SP-03", 20);

        System.out.println("1. Cac khoa:");
        for (String key : tonKho.keySet()) {
            System.out.println(key);
        }

        System.out.println("2. Cac gia tri:");
        for (Integer value : tonKho.values()) {
            System.out.println(value);
        }

        System.out.println("3. Cac cap khoa-gia tri:");
        for (Map.Entry<String, Integer> entry : tonKho.entrySet()) {
            System.out.println(entry.getKey() + " = " + entry.getValue());
        }

        System.out.println("4. Xoa san pham het hang:");
        Iterator<Map.Entry<String, Integer>> iterator =
            tonKho.entrySet().iterator();

        while (iterator.hasNext()) {
            Map.Entry<String, Integer> entry = iterator.next();
            if (entry.getValue() == 0) {
                iterator.remove();
            }
        }
    }
}
~~~

Trong ví dụ, keySet() thể hiện danh sách mã sản phẩm, values() thể hiện các số lượng và entrySet() thể hiện từng bản ghi hoàn chỉnh. Vòng lặp cuối dùng iterator tường minh vì cần xóa phần tử trong khi duyệt.

Một quy tắc lựa chọn nhanh:

| Nhu cầu | View nên dùng |
|---|---|
| Chỉ kiểm tra hoặc xử lý khóa | keySet() |
| Chỉ tổng hợp hoặc lọc giá trị | values() |
| Cần khóa và giá trị cùng lúc | entrySet() |
| Cần xóa ánh xạ trong lúc duyệt | Iterator của view tương ứng, gọi iterator.remove() |

## Thứ tự duyệt phụ thuộc implementation

Hợp đồng Map không đảm bảo mọi implementation duyệt theo cùng một thứ tự. Cần phân biệt cấu trúc dữ liệu bên dưới:

| Implementation | Thứ tự duyệt thường được đảm bảo |
|---|---|
| HashMap | Không đảm bảo thứ tự cụ thể |
| LinkedHashMap | Thứ tự liên kết, thường là thứ tự chèn; có thể cấu hình access-order |
| TreeMap | Theo thứ tự khóa tự nhiên hoặc Comparator |
| ConcurrentHashMap | Không đảm bảo thứ tự cụ thể |

Không nên viết kiểm thử phụ thuộc vào thứ tự của HashMap. Nếu đầu ra cần ổn định theo thứ tự thêm, chọn LinkedHashMap. Nếu cần sắp xếp theo khóa, chọn TreeMap hoặc sắp xếp dữ liệu sau khi thu thập.

Thứ tự của ba view phản ánh thứ tự duyệt mà implementation của map cung cấp. keySet(), values() và entrySet() không tự áp dụng một thứ tự riêng.

## Thay đổi Map trong khi duyệt

Ba view là các collection gắn với map, vì vậy thay đổi cấu trúc map trong khi iterator đang hoạt động cần tuân theo hợp đồng của implementation.

- Với HashMap, LinkedHashMap và TreeMap, iterator thường là fail-fast. Thêm hoặc xóa ánh xạ trực tiếp qua map trong khi duyệt có thể làm iterator ném ConcurrentModificationException.
- Nếu cần xóa phần tử hiện tại, dùng iterator.remove() sau một lần next() hợp lệ. Thao tác này được hỗ trợ bởi các iterator của những view chuẩn trên các implementation thông dụng như HashMap.
- Không gọi remove() hai lần liên tiếp mà chưa gọi next() mới; Iterator sẽ ném IllegalStateException.
- Thay giá trị của ánh xạ đang xét cần tuân theo khả năng của Map.Entry.setValue() hoặc API của map. setValue() là thao tác tùy chọn.
- Với ConcurrentHashMap, iterator có tính weakly consistent: nó có thể phản ánh một số thay đổi xảy ra trong lúc duyệt và không ném ConcurrentModificationException chỉ vì có cập nhật đồng thời. Nó không phải ảnh chụp bất biến tại thời điểm bắt đầu.

Fail-fast chỉ là cơ chế phát hiện lỗi sử dụng theo kiểu best-effort, không phải cơ chế đồng bộ luồng. Không dùng ConcurrentModificationException để điều phối nhiều luồng. Nếu nhiều luồng cùng cập nhật dữ liệu, hãy chọn cấu trúc đồng thời phù hợp hoặc đồng bộ truy cập theo yêu cầu ứng dụng.

## Map rỗng và giá trị null

Map rỗng vẫn cung cấp ba view hợp lệ:

- keySet() trả một tập khóa rỗng.
- values() trả một collection giá trị rỗng.
- entrySet() trả một tập entry rỗng.

Iterator lấy từ các view này vẫn hợp lệ. hasNext() trả false và next() ném NoSuchElementException. Không cần kiểm tra view hoặc iterator có phải null hay không.

Chính sách null phụ thuộc implementation. HashMap cho phép một khóa null và các giá trị null; TreeMap thường không chấp nhận khóa null với thứ tự tự nhiên, trừ khi comparator hỗ trợ; ConcurrentHashMap không cho phép khóa hoặc giá trị null. Vì vậy, khi duyệt values(), một giá trị null có thể là dữ liệu thật với một số map. Không dùng null để đại diện cho việc iterator đã hết phần tử.

Nếu cần phân biệt khóa không tồn tại với khóa ánh xạ đến null trong một map cho phép null, containsKey(key) là phép kiểm tra rõ ràng. get(key) trả null trong cả hai trường hợp nên không đủ để phân biệt.

## Kiểm thử ba view và thao tác xóa

Kiểm thử nên xác nhận ba view phản ánh cùng một map, values() có thể có giá trị trùng, entrySet() giữ được quan hệ khóa-giá trị và iterator.remove() xóa đúng ánh xạ:

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.util.Arrays;
import java.util.HashMap;
import java.util.Iterator;
import java.util.LinkedHashMap;
import java.util.Map;
import org.junit.jupiter.api.Test;

class MapIterationTest {
    @Test
    void baViewCungPhanAnhCacAnhXaTrongMap() {
        Map<String, Integer> map = new LinkedHashMap<>();
        map.put("A", 10);
        map.put("B", 10);

        assertEquals(2, map.keySet().size());
        assertEquals(Arrays.asList(10, 10),
            new java.util.ArrayList<>(map.values()));
        assertEquals(2, map.entrySet().size());
        assertTrue(map.entrySet().contains(
            new java.util.AbstractMap.SimpleEntry<>("A", 10)
        ));
    }

    @Test
    void xoaAnhXaBangIteratorCuaEntrySet() {
        Map<String, Integer> map = new HashMap<>();
        map.put("A", 0);
        map.put("B", 5);

        Iterator<Map.Entry<String, Integer>> iterator =
            map.entrySet().iterator();

        while (iterator.hasNext()) {
            if (iterator.next().getValue() == 0) {
                iterator.remove();
            }
        }

        assertFalse(map.containsKey("A"));
        assertEquals(Integer.valueOf(5), map.get("B"));
    }

    @Test
    void iteratorCuaMapRongVanHopLe() {
        Map<String, Integer> map = new HashMap<>();

        assertFalse(map.keySet().iterator().hasNext());
        assertFalse(map.values().iterator().hasNext());
        assertFalse(map.entrySet().iterator().hasNext());
    }

    @Test
    void valuesCoTheChuaGiaTriTrungNhau() {
        Map<String, Integer> map = new HashMap<>();
        map.put("A", 7);
        map.put("B", 7);

        assertEquals(2, map.values().size());
        assertEquals(2, map.keySet().stream().filter(
            key -> map.get(key).equals(7)
        ).count());
    }
}
~~~

Ở kiểm thử cuối, điều kiện lọc khóa trả về số khóa có giá trị 7, vì vậy kết quả đúng phải là 2. Nếu muốn kiểm tra số giá trị duy nhất, cần chuyển values() thành một Set; không được nhầm số giá trị phân biệt với số ánh xạ. Kiểm thử này cũng nhắc rằng values() có thể chứa phần tử trùng lặp dù keySet() không có khóa trùng.

## Nguyên tắc áp dụng

- Map không triển khai Iterable trực tiếp; hãy duyệt qua keySet(), values() hoặc entrySet().
- Chọn keySet() khi chỉ cần khóa, values() khi chỉ cần giá trị và entrySet() khi cần cả hai.
- Ưu tiên entrySet() thay cho keySet() cộng map.get(key) nếu xử lý từng cặp ánh xạ.
- Nhớ rằng values() có thể chứa giá trị trùng lặp; khóa mới là thành phần duy nhất trong map.
- Không giả định thứ tự duyệt của HashMap; chọn implementation phù hợp nếu thứ tự có ý nghĩa.
- Khi xóa trong lúc duyệt, dùng iterator.remove() sau next() hợp lệ.
- Hiểu chính sách fail-fast hoặc weakly consistent của implementation; chúng không thay thế cơ chế đồng bộ luồng.

Ba view giúp Map tham gia vào mô hình duyệt chung của Java mà vẫn giữ được ý nghĩa khóa-giá trị. Khi chọn view đúng với dữ liệu cần xử lý, vòng lặp rõ ràng hơn và giảm nguy cơ sửa map sai cách trong lúc duyệt.
