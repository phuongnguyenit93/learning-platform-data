# Đánh giá rủi ro sửa một nơi nhưng bỏ sót nơi khác

## Mục tiêu bài học

Trong chương **Mã trùng lặp**, một rủi ro quan trọng của **Duplicate Code** không nằm ở số dòng bị sao chép, mà ở khả năng **một yêu cầu thay đổi phải được áp dụng tại nhiều vị trí, nhưng người sửa chỉ cập nhật một phần**. Sau đó các luồng có thể tính ra kết quả khác nhau, giữ quy tắc cũ hoặc xử lý lỗi không nhất quán. Sự khác biệt đôi khi chỉ xuất hiện ở một tổ hợp đầu vào hiếm gặp, khiến bug tồn tại lâu mà không được nhận ra.

Bài học này thuộc phạm vi nhận diện code smell — **Long Method, Large Class, Duplicate Code, Feature Envy, Shotgun Surgery** và các dấu hiệu liên quan — để nhận biết rủi ro trách nhiệm và khả năng bảo trì. Trọng tâm là **đánh giá nguy cơ bỏ sót nơi sửa bằng ngữ cảnh, test và bằng chứng thay đổi**, rồi chọn refactoring phù hợp thay vì áp dụng nguyên tắc “đừng lặp code” một cách máy móc.

Sau bài học, bạn có thể:

- Phân biệt đoạn code **giống cú pháp** với những nơi **đang thực thi cùng một quy tắc nghiệp vụ**.
- Lập danh sách những vị trí có thể phải cập nhật khi một chính sách thay đổi.
- Đánh giá rủi ro **khác biệt âm thầm** qua tác động nghiệp vụ, phạm vi lan truyền, xác suất bỏ sót và khả năng phát hiện.
- Thiết kế phép kiểm chứng như **differential test**, **contract test**, **characterization test** và kiểm thử theo đường hành vi.
- Quyết định khi nào nên trích xuất logic chung, phiên bản hóa chính sách, giữ hai triển khai độc lập hoặc chỉ bổ sung cảnh báo/test.
- Viết một bản ghi rủi ro rõ ràng để reviewer xác minh phạm vi thay đổi.

## 1. Vì sao Duplicate Code có thể biến một thay đổi thành nhiều cơ hội gây lỗi?

Giả sử tính phí xử lý đơn hàng được triển khai tại hai chỗ:

- **Màn hình xem trước:** hiển thị số tiền khách sẽ thanh toán.
- **Luồng chốt đơn:** tính số tiền thật sự yêu cầu cổng thanh toán thu.

Lúc đầu cả hai dùng quy tắc giống nhau. Sau khi có chính sách mới, một lập trình viên sửa hàm xem trước nhưng không biết hàm chốt đơn vẫn còn bản sao công thức cũ.

Hệ quả là **giao diện hiển thị một số, nhưng hệ thống thu một số khác**. Trong những trường hợp được giới hạn bởi mức phí tối thiểu hoặc tối đa, hai kết quả vẫn có thể trùng nhau; sự cố chỉ lộ ra với các đơn ở giữa khoảng giá.

Đây là dạng rủi ro **change omission** — bỏ sót một vị trí cần thay đổi. Nó thường đi cùng ba vấn đề:

1. **Tính phân tán của quy tắc:** một quyết định nghiệp vụ không có điểm sở hữu rõ ràng.
2. **Thiếu khả năng quan sát:** không có bản đồ cho biết những đường xử lý nào phải cùng thay đổi.
3. **Kiểm thử không tương xứng:** test từng hàm có thể đều xanh dù các hàm dùng **hai phiên bản quy tắc khác nhau**.

Nhưng không phải hai đoạn giống nhau đều bắt buộc phải sửa cùng lúc. Có thể một đoạn tính giá hiện hành, trong khi đoạn khác cố ý tái hiện **chính sách lịch sử** để đối soát hóa đơn. Trường hợp đó, việc sửa cả hai lại là nguyên nhân gây bug.

**Kết luận đầu tiên: rủi ro bỏ sót chỉ có ý nghĩa khi các vị trí thực sự có nghĩa vụ thay đổi cùng nhau.** Phải xác nhận nghĩa vụ ấy trước khi gộp code.

## 2. Nhận diện ba dạng trùng lặp dễ bị nhầm

| Dạng | Ví dụ quan sát | Câu hỏi cần xác minh |
| --- | --- | --- |
| **Trùng cú pháp** | Hai hàm có cùng các dòng `if`, `map` và `round` | Chúng có cùng quy tắc, dữ liệu và hợp đồng lỗi không? |
| **Trùng ngữ nghĩa** | Hai hàm viết khác cú pháp nhưng cùng xác định phí xử lý theo một chính sách | Chúng có phải cùng đổi khi chính sách cập nhật không? |
| **Trùng cấu trúc do giao thức/kỹ thuật** | Nhiều adapter ánh xạ một số field tương tự nhau | Có sự khác biệt có chủ đích theo version, nhà cung cấp hay bounded context không? |

Hai đoạn giống nhau về mặt văn bản có thể khác ngữ nghĩa; hai đoạn khác cú pháp có thể là **bản sao cùng một quyết định nghiệp vụ**. Vì vậy, công cụ tìm clone chỉ nên tạo **danh sách ứng viên**, không tự quyết định cần trích xuất abstraction nào.

### Ví dụ khác cú pháp nhưng cùng quy tắc

```ts
// Luồng A
const eligible = subtotalVnd >= 100_000 && tier === "GOLD";

// Luồng B
const eligible = tier === "GOLD" ? subtotalVnd >= 100_000 : false;
```

Nếu cả hai dùng cùng khái niệm `subtotalVnd`, cùng thời điểm áp dụng và cùng chính sách, chúng có thể là **semantic duplication**. Chỉ thay một ngưỡng ở luồng A khiến kết quả phân kỳ, dù tìm kiếm bằng mẫu văn bản có thể không phát hiện luồng B.

### Ví dụ giống cú pháp nhưng không nên tự gộp

```ts
// Chỉ minh họa biểu thức, không phải toàn bộ chính sách.
const currentFee = Math.round(currentSubtotal * 0.02);
const historicalFee = Math.round(originalSubtotal * 0.02);
```

Nếu `historicalFee` là giá trị dùng để tái dựng một giao dịch cũ theo phiên bản chính sách đã có hiệu lực, việc thay cả hai thành 3% có thể làm sai lịch sử. Muốn biết có nên dùng chung, phải kiểm tra **mốc thời gian, nguồn dữ liệu và ý nghĩa hợp đồng**.

## 3. Ví dụ xuyên suốt: lệch phí giữa xem trước và chốt đơn

Một hệ thống thương mại điện tử dùng quy tắc minh họa:

- Phí xử lý ban đầu bằng **2%** tổng tiền hàng.
- Phí tối thiểu **500 VND**, tối đa **20.000 VND**.
- Giá trị tiền tính bằng **VND nguyên** và làm tròn tới số nguyên gần nhất theo `Math.round`.
- Tổng tiền hàng hợp lệ nằm trong phạm vi `1` đến `1_000_000_000` VND.

Giả sử có hai cách triển khai độc lập:

```ts
function previewProcessingFeeVnd(subtotalVnd: number): number {
  const percentageFee = Math.round(subtotalVnd * 0.02);
  return Math.max(500, Math.min(20_000, percentageFee));
}

function chargeProcessingFeeVnd(subtotalVnd: number): number {
  const percentageFee = Math.round(subtotalVnd * 0.02);
  return Math.max(500, Math.min(20_000, percentageFee));
}
```

Đây là đoạn mã **cố ý trùng lặp để minh họa**, không phải quy tắc tài chính thực tế. Việc kiểm tra đầu vào được giả định thực hiện ở biên trước khi gọi.

### 3.1. Yêu cầu thay đổi

Giả sử có yêu cầu nghiệp vụ:

> “Các đơn hàng mới tạo từ **00:00 UTC ngày 01/11/2026** áp dụng phí xử lý **3%**; các đơn trước mốc đó vẫn dùng 2%. Giới hạn tối thiểu và tối đa không thay đổi.”

Một lập trình viên sửa giao diện xem trước:

```ts
function previewProcessingFeeVnd(subtotalVnd: number): number {
  const percentageFee = Math.round(subtotalVnd * 0.03);
  return Math.max(500, Math.min(20_000, percentageFee));
}

// Hàm chốt đơn bị bỏ sót, vẫn dùng 2%.
function chargeProcessingFeeVnd(subtotalVnd: number): number {
  const percentageFee = Math.round(subtotalVnd * 0.02);
  return Math.max(500, Math.min(20_000, percentageFee));
}
```

Vấn đề còn nghiêm trọng hơn việc hai hàm khác tỷ lệ: cả hai đều **chưa xét thời điểm tạo đơn**, nên ngay cả khi đổi cả hai thành 3%, các đơn cũ cũng có thể bị tính sai. Đây là lý do đánh giá rủi ro phải bắt đầu từ **hợp đồng thay đổi đầy đủ**, không chỉ từ dòng `0.02`.

### 3.2. Phát hiện bằng dữ liệu đại diện

| Tổng tiền hàng | Phí khi dùng 2% | Phí khi dùng 3% | Sai khác nếu một đường bị bỏ sót |
| ---: | ---: | ---: | ---: |
| 10.000 VND | 500 VND | 500 VND | 0 VND |
| 100.000 VND | 2.000 VND | 3.000 VND | 1.000 VND |
| 500.000 VND | 10.000 VND | 15.000 VND | 5.000 VND |
| 2.000.000 VND | 20.000 VND | 20.000 VND | 0 VND |

Vì có `min` và `max`, **chỉ test đơn rất nhỏ hoặc rất lớn có thể bỏ lỡ sự phân kỳ**. Test phải bao gồm các giá trị **bên trong vùng không chạm ngưỡng** và các điểm biên.

Ở đây, sự khác biệt 1.000 hay 5.000 VND mỗi đơn chỉ là kết quả ví dụ. Mức độ ảnh hưởng thực tế còn tùy lưu lượng, quy định hoàn tiền, kỳ kế toán, khiếu nại và khả năng đối soát; không nên tự nhân thành “thiệt hại dự kiến” khi chưa có số liệu.

### 3.3. Đường tác động nghiệp vụ

```mermaid
flowchart TD
    P["Thay đổi chính sách 2% → 3% theo ngày hiệu lực"]
    P --> A["Luồng xem trước"]
    P --> B["Luồng chốt đơn"]
    P --> C["Khả năng còn nơi dùng chung chính sách"]
    A --> D["Khách thấy phí trên giao diện"]
    B --> E["Gateway nhận số tiền cần thu"]
    C --> F["Job / API / báo cáo liên quan"]
    D --> G{"Các đường có cùng nghĩa vụ áp dụng chính sách?"}
    E --> G
    F --> G
    G -- "Có" --> H["Kiểm tra cùng phiên bản và cùng kết quả"]
    G -- "Không" --> I["Ghi nhận khác biệt có chủ đích"]
```

Sơ đồ chỉ hướng điều tra. Không khẳng định hệ thống thật có đúng các thành phần trên; mỗi caller và consumer phải được xác minh bằng code, cấu hình và hợp đồng tích hợp.

## 4. Lập bản đồ nơi sửa: đừng chỉ tìm chuỗi giống nhau

Khi nhận yêu cầu “đổi tỷ lệ phí”, đừng chỉ tìm `0.02` rồi thay tất cả thành `0.03`. Một số nơi có thể dùng:

- Biến `PROCESSING_FEE_RATE` hoặc hằng số cấu hình.
- Phép chia `subtotalVnd / 50` thay cho nhân `0.02`.
- Bảng chính sách lấy từ database.
- Một nhánh `switch`, strategy hay adapter riêng.
- Giá trị đã **được chốt tại thời điểm giao dịch**, không được tính lại.
- Công thức cho một thị trường hoặc phiên bản API khác.

Một bản đồ **đường thực thi – quy tắc – bên sở hữu** giúp phân biệt ai thực sự cần thay đổi.

| Điểm sử dụng giả định | Mục đích | Có nên đổi theo quy tắc mới? | Cần kiểm chứng |
| --- | --- | --- | --- |
| Checkout preview cho đơn mới | Hiển thị phí trước khi xác nhận | **Có**, nếu cùng thời điểm chính sách | Nguồn subtotal và thời điểm hiệu lực |
| Charge order | Tính tiền thực thu | **Có**, khi đơn thuộc phiên bản mới | Bất biến giữa báo giá và lệnh thu |
| API báo giá trên thiết bị di động | Dự tính chi phí | **Có thể có** | Version client và hợp đồng giá |
| Invoice snapshot đã phát hành | Lưu giá trị đã chốt | **Không tự tính lại** | Quy tắc bất biến hóa đơn |
| Refund cho giao dịch cũ | Tính hoàn tiền theo điều kiện riêng | **Chưa biết** | Chính sách hoàn tiền và phí gốc |
| Báo cáo đối soát | Tổng hợp dữ liệu lưu | **Không mặc định** | Có dùng số thực thu hay công thức tái tính? |
| Batch xử lý đơn tồn đọng | Có thể chốt đơn tạo trước ngày hiệu lực | **Phụ thuộc ngữ cảnh** | Căn cứ tính là ngày tạo hay ngày xử lý? |

Những dòng “có thể” và “chưa biết” không phải câu trả lời lấp chỗ trống. Chúng là **các mục cần xác minh** trước khi refactoring hoặc cập nhật tất cả nơi dùng.

### Tạo danh sách kiểm chứng nhỏ

```text
C-01: Checkout preview phải dùng đúng phiên bản chính sách theo đơn.
C-02: Charge order phải dùng cùng kết quả với phiên bản áp dụng cho đơn.
C-03: Hóa đơn đã phát hành không bị tự tính lại theo tỷ lệ hiện tại.
C-04: API mobile và job liên quan đã được truy vết hoặc nêu phạm vi chưa biết.
C-05: Đường refund và báo cáo đã được phân loại: dùng phí gốc hay tính lại?
```

Một vị trí chỉ được đánh dấu **không liên quan** khi có căn cứ về ý nghĩa/hợp đồng, không phải vì công cụ tìm kiếm không tìm thấy nó.

## 5. Đánh giá rủi ro bỏ sót bằng bốn chiều

**Rủi ro = khả năng phân kỳ × hậu quả**, nhưng thực tế rất khó ước lượng chính xác các xác suất nếu không có số liệu. Hữu ích hơn là đánh giá có cấu trúc theo những chiều rõ ràng:

| Chiều | Thấp hơn khi | Cao hơn khi |
| --- | --- | --- |
| **Hậu quả nếu sai** | Khác biệt chỉ ảnh hưởng hiển thị nội bộ dễ sửa | Sai số tiền, quyền truy cập, dữ liệu pháp lý/kế toán, bảo mật |
| **Số đường áp dụng và phạm vi** | Một nơi sở hữu, ít caller, hợp đồng rõ | Nhiều API, job, event, client hoặc repo cùng dùng |
| **Khả năng bỏ sót** | Có bản đồ caller, chủ sở hữu quy tắc và test rõ | Clone khác cú pháp, ít tài liệu, nhiều đội và phiên bản |
| **Khả năng phát hiện sớm** | Có test đối chiếu và quan sát kết quả tại mỗi đường | Test chỉ kiểm trường hợp thông thường, không đo kết quả tương ứng |

Có thể thêm **tần suất thay đổi chính sách** và **mức độ thay đổi đồng thời**. Quy tắc đổi hằng tuần tại nhiều nơi thường có rủi ro bảo trì khác quy tắc gần như bất biến.

### Bảng phân loại ưu tiên minh họa

| Mức ưu tiên | Tình huống | Cách xử lý |
| --- | --- | --- |
| **Cao** | Hai đường tính số tiền thực thu, không có test so sánh và chưa xác định hết caller | Tìm đầy đủ vùng áp dụng, bổ sung test hợp đồng trước khi đổi |
| **Trung bình** | Hai chỗ format nội dung ít rủi ro nhưng thường bị lệch khi đổi mẫu | Kiểm tra ý nghĩa; có thể tập trung format hoặc thêm test tương thích |
| **Thấp** | Hai phép chuyển đổi đơn giản, không phải cùng chính sách, ít thay đổi | Ghi nhận khác biệt; không cần ép gộp |

Mức trên là **định tính theo ví dụ**, không phải một điểm số chuẩn hay cam kết rằng mọi hệ thống phải áp dụng đúng ba mức ấy.

### Một biểu mẫu rủi ro hữu ích

```text
Quy tắc bị trùng: Phí xử lý đơn hàng
Yêu cầu thay đổi: 2% -> 3% cho đơn tạo từ 2026-11-01T00:00:00Z
Các đường nghi liên quan: preview, charge, mobile quote, ...
Bên chịu tác động: khách hàng, gateway, hóa đơn, kế toán
Bằng chứng xác nhận cùng chính sách: [hợp đồng, test, owner]
Nơi cố ý khác chính sách: invoice snapshot, ...
Điểm dễ bỏ sót: công thức tương đương, job ngoài luồng checkout
Khả năng phát hiện: test tỷ lệ và mốc hiệu lực, đối soát preview/charge
Quyết định: [trích xuất policy / giữ riêng và ghi version / ...]
Điều chưa xác minh: ...
```

## 6. Tìm bằng chứng: từ code, người sở hữu quy tắc đến dữ liệu thực thi

Không thể chỉ dựa vào độ giống nhau của văn bản. Mỗi nguồn dữ liệu trả lời một phần câu hỏi.

| Nguồn | Có thể xác minh | Giới hạn |
| --- | --- | --- |
| **Code search / clone detection** | Vị trí giống hoặc gần giống cú pháp | Có thể bỏ lỡ semantic clone hoặc báo nhầm đoạn code khác nghĩa |
| **Call graph / Find References** | Caller, nhánh truy cập, ảnh hưởng chữ ký | Khó thấy reflection, dynamic dispatch hoặc consumer ngoài repo |
| **Lịch sử commit / bug report** | Vị trí từng sửa cùng nhau, bug bỏ sót trước đó | Một commit lớn không chứng minh các phần cùng trách nhiệm |
| **Hợp đồng nghiệp vụ** | Điều gì *phải* giống hoặc *cố ý* khác | Tài liệu có thể cũ; cần phiên bản và ngày hiệu lực |
| **Unit/characterization test** | Hành vi hiện hành của từng đường | Có thể chỉ khóa một lỗi lịch sử hoặc thiếu dữ liệu biên |
| **Integration/contract test** | Kết quả giữa các thành phần, schema và side effect | Stub có thể không phản ánh đủ hệ thống ngoài |
| **Log/trace/metrics** | Phân kỳ thực tế, tần suất và vị trí lỗi | Mẫu quan sát không chứng minh không còn đường khác |

**Thứ tự hợp lý:** tìm ứng viên → xác nhận ý nghĩa và chủ sở hữu chính sách → truy vết đường thực thi → bổ sung phép kiểm chứng → chọn refactoring.

Nếu không truy cập được consumer ngoài repo, hãy ghi rõ **phạm vi chưa được xác minh** trong PR thay vì kết luận “không có consumer khác”.

## 7. Phép thử giúp phát hiện “sửa một chỗ, quên một chỗ”

Các test riêng rẽ có thể đều đạt nếu mỗi đường đang được kiểm tra bằng chính kết quả cũ của mình. Cần thêm một **cam kết liên đường** khi nghiệp vụ yêu cầu chúng tương đương.

### 7.1. Differential test

Khi hai đường được xác nhận phải dùng **cùng một chính sách** với cùng input/ngữ cảnh, có thể chạy chúng với cùng tập dữ liệu và so sánh kết quả.

```ts
type FeeCase = {
  subtotalVnd: number;
  orderCreatedAtUtcMs: number;
};

// Pseudocode minh họa: hai adapter phải được dựng bằng cùng dữ liệu nghiệp vụ.
for (const testCase of feeCases) {
  const preview = await previewFeeForOrder(testCase);
  const charge = await chargeFeeForOrderInTestMode(testCase);

  expect(preview).toEqual(charge);
}
```

`chargeFeeForOrderInTestMode` ở đây là **test adapter giả định**, không phải hàm có sẵn và không được thực hiện giao dịch thanh toán thật. Differential test phải so sánh **số phí dự kiến** trước khi gọi gateway hoặc dùng môi trường giả lập an toàn.

Quan trọng: nếu một đường là **invoice lịch sử** và đường kia là **quote hiện tại**, không được đặt kỳ vọng bằng nhau khi hai đường có **hợp đồng khác nhau**.

### 7.2. Test theo mốc hiệu lực

Chính sách mới áp dụng từ một thời điểm UTC cụ thể. Hãy kiểm tra:

- Ngay **trước** mốc hiệu lực: vẫn dùng 2%.
- **Đúng** mốc hiệu lực: dùng 3%.
- **Sau** mốc hiệu lực: dùng 3%.
- Các đơn tạo trước mốc nhưng xử lý sau mốc: quyết định theo **ngày tạo đơn** nếu đó là hợp đồng đã chốt.

Tránh dùng `Date.now()` trực tiếp trong các đường tính giá nếu chính sách phụ thuộc một thời điểm lịch sử của đơn. Thời gian dùng để quyết định phải có **nguồn sở hữu và cách biểu diễn thống nhất**.

### 7.3. Test biên để không bị min/max che giấu sự khác biệt

Với công thức ví dụ, test tổng tiền 10.000 VND và 2.000.000 VND đều không phân biệt được 2% với 3%, vì phí bị chặn ở mức tối thiểu/tối đa. Nên thêm:

- **100.000 VND** và **500.000 VND**: nằm trong vùng phân biệt tỷ lệ.
- Giá trị sát ranh giới kích hoạt phí tối thiểu/tối đa.
- Dữ liệu hợp lệ ở miền giá trị lớn nhất đã cam kết.
- Ca đầu vào sai: 0, âm, số lẻ hoặc số không an toàn nếu contract cấm.

### 7.4. Property-based / metamorphic test

Nếu hợp đồng cho biết phí **không giảm khi subtotal tăng** trong cùng phiên bản và luôn nằm từ 500 đến 20.000 VND với đơn hợp lệ, có thể kiểm tra các thuộc tính ấy trên nhiều dữ liệu. Tuy nhiên, test thuộc tính **không thay thế** test giá trị cụ thể: cả hai tỷ lệ 2% và 3% đều có thể thỏa các thuộc tính chung nhưng vẫn lệch chính sách.

### 7.5. Contract test và test đường tích hợp

Đối chiếu không chỉ số phí mà còn **đơn vị tiền, mã lỗi, mốc hiệu lực, giá trị đã chốt** và dữ liệu đưa tới gateway. Nếu preview/charge dùng cùng một hàm nhưng một đường làm tròn lại sau đó, lỗi vẫn xảy ra ở tầng tích hợp.

## 8. Ví dụ refactoring: tập trung một quy tắc và chọn phiên bản rõ ràng

Khi đã xác nhận **preview và charge cùng áp dụng một chính sách xử lý phí theo ngày tạo đơn**, có thể đưa phép tính vào một hàm thuần túy. Cách này giảm hai bản sao công thức và biểu diễn rõ quy tắc phiên bản.

```ts
type ProcessingFeePolicyVersion = "V1" | "V2";

const NEW_POLICY_FROM_UTC_MS = Date.parse("2026-11-01T00:00:00Z");

type ProcessingFeeInput = Readonly<{
  subtotalVnd: number;
  orderCreatedAtUtcMs: number;
}>;

function getPolicyVersion(
  orderCreatedAtUtcMs: number
): ProcessingFeePolicyVersion {
  if (!Number.isFinite(orderCreatedAtUtcMs)) {
    throw new Error("INVALID_ORDER_TIMESTAMP");
  }
  return orderCreatedAtUtcMs >= NEW_POLICY_FROM_UTC_MS
    ? "V2"
    : "V1";
}

function calculateProcessingFeeVnd(
  input: ProcessingFeeInput
): number {
  if (
    !Number.isSafeInteger(input.subtotalVnd)
    || input.subtotalVnd < 1
    || input.subtotalVnd > 1_000_000_000
  ) {
    throw new Error("INVALID_SUBTOTAL");
  }

  const version = getPolicyVersion(input.orderCreatedAtUtcMs);
  const rateBasisPoints = version === "V2" ? 300 : 200;
  const percentageFeeVnd = Math.round(
    input.subtotalVnd * rateBasisPoints / 10_000
  );

  return Math.max(500, Math.min(20_000, percentageFeeVnd));
}
```

Trong ví dụ, **200 basis points = 2%**, **300 basis points = 3%**. Giới hạn subtotal làm phép nhân an toàn trong miền số nguyên biểu diễn chính xác của JavaScript; chính sách làm tròn vẫn phải được nghiệp vụ xác nhận. Mã trên minh họa **quy tắc giả định**, không phải một đề xuất mặc định cho mọi hệ thống thanh toán.

Khi dùng, **hai đường** lấy đầu vào từ cùng khái niệm thời điểm tạo đơn:

```ts
function previewFee(order: {
  subtotalVnd: number;
  createdAtUtcMs: number;
}): number {
  return calculateProcessingFeeVnd({
    subtotalVnd: order.subtotalVnd,
    orderCreatedAtUtcMs: order.createdAtUtcMs
  });
}

function feeToCharge(order: {
  subtotalVnd: number;
  createdAtUtcMs: number;
}): number {
  return calculateProcessingFeeVnd({
    subtotalVnd: order.subtotalVnd,
    orderCreatedAtUtcMs: order.createdAtUtcMs
  });
}
```

Điểm quan trọng không phải chỉ là hai wrapper gọi chung một hàm. Ta còn phải đảm bảo:

- **Cùng nguồn subtotal:** một đường không được lấy tổng trước giảm giá trong khi đường kia dùng tổng sau giảm giá nếu hợp đồng nói hai đường tương đương.
- **Cùng thời điểm và phiên bản:** không để một đường dùng `Date.now()`, đường kia dùng `createdAtUtcMs`.
- **Cùng đơn vị tiền và quy tắc rounding:** không round lần thứ hai ở adapter.
- **Không tính lại lịch sử đã chốt:** hóa đơn hoặc giao dịch đã ghi có thể phải đọc phí snapshot cũ thay vì gọi hàm theo chính sách mới.
- **Giữ các side effect hiện có:** không tự thay thứ tự charge, lưu DB hoặc phát event khi chỉ trích xuất phép tính.

### Ví dụ test cho chính sách chung

```ts
// Mã giả theo phong cách Jest/Vitest.
const before = Date.parse("2026-10-31T23:59:59Z");
const atCutover = Date.parse("2026-11-01T00:00:00Z");

expect(calculateProcessingFeeVnd({
  subtotalVnd: 100_000,
  orderCreatedAtUtcMs: before
})).toBe(2_000);

expect(calculateProcessingFeeVnd({
  subtotalVnd: 100_000,
  orderCreatedAtUtcMs: atCutover
})).toBe(3_000);

expect(calculateProcessingFeeVnd({
  subtotalVnd: 10_000,
  orderCreatedAtUtcMs: atCutover
})).toBe(500);

expect(calculateProcessingFeeVnd({
  subtotalVnd: 2_000_000,
  orderCreatedAtUtcMs: atCutover
})).toBe(20_000);
```

Một test thêm trong lớp tích hợp cần xác nhận giá trị **thực sự chuyển đến adapter thanh toán** bằng với kết quả preview tương ứng, không chỉ so sánh hai wrapper thuần túy.

### Khi nào không nên “gộp vào một hàm”?

Nếu hệ thống có nhiều vùng thị trường, nhiều loại giao dịch hoặc hợp đồng lịch sử khác nhau, nên **làm rõ phiên bản và ngữ cảnh**, không dùng một hàm toàn cục lấy “tỷ lệ mới nhất” cho mọi nơi.

Có thể cần:

- **Policy theo version** với tên rõ ràng.
- **Strategy** nếu có các biến thể thường xuyên thay đổi nhưng chung một hợp đồng ổn định.
- **Snapshot bất biến** tại thời điểm chốt giá hoặc phát hành hóa đơn.
- **Adapter riêng** cho version API hoặc nhà cung cấp khác nhau.

Một abstraction tốt giúp thay đổi **đúng những nơi phải cùng thay đổi** và giữ độc lập **những nơi được phép khác nhau**.

## 9. Khi giữ code trùng nhau có thể hợp lý

Không phải lúc nào việc loại trùng lặp cũng cải thiện khả năng bảo trì. Một số tình huống cần xem kỹ:

| Trường hợp | Vì sao không nên vội gộp | Hành động phù hợp |
| --- | --- | --- |
| Chính sách ở hai bounded context do hai đội sở hữu | Mỗi bên có lifecycle và version khác nhau | Định nghĩa hợp đồng trao đổi, không ép dùng chung mọi implementation |
| Lưu lịch sử theo chính sách tại thời điểm giao dịch | Cập nhật logic cũ có thể làm sai đối soát | Lưu snapshot/version, test hồi quy dữ liệu cũ |
| Adapter của hai vendor cùng cú pháp nhưng lỗi khác nghĩa | Một helper chung có thể che mất semantics retry/timeout | Giữ adapter riêng; dùng port chung khi hợp đồng thật sự tương thích |
| Prototype hoặc mã ít thay đổi, sự khác biệt đã rõ | Tạo abstraction có thể thêm phụ thuộc và công sức điều hướng | Ghi nhận sự giống nhau, ưu tiên vấn đề có tác động thật |
| Hai đoạn có thể tách hướng trong tương lai | Gộp sớm có thể gây “wrong abstraction” | Giữ riêng với test/rationale, xem lại khi có bằng chứng cùng thay đổi |

Câu hỏi quyết định: **“Khi một quy tắc thay đổi, hai nơi này có bắt buộc đổi cùng nhau không?”** Nếu không, giữ hai bản riêng có thể là lựa chọn đúng về thiết kế.

## 10. Kỹ thuật refactoring chọn theo nguyên nhân phân kỳ

| Vấn đề đã được xác minh | Kỹ thuật có thể cân nhắc | Điểm cần chú ý |
| --- | --- | --- |
| Hai khối tính toán thuần túy thực thi cùng chính sách | **Extract Function** | Đầu vào, đầu ra, mã lỗi và rounding phải thống nhất |
| Cùng chính sách nhưng có biến thể theo ngữ cảnh | **Parameterize Function / Policy Object** | Không nhồi các cờ boolean làm hợp đồng khó hiểu |
| Nhiều lớp sở hữu cùng quyết định nghiệp vụ | **Move Method / Extract Class** | Xác định ai sở hữu dữ liệu và bất biến; tránh Feature Envy mới |
| Logic phân tán khiến thêm một chính sách phải sửa nhiều nơi | **Strategy / Dispatch theo version** | Chỉ tạo điểm mở rộng khi có biến thể thực sự |
| Hợp đồng lịch sử và hiện tại khác nhau | **Versioned Policy / Snapshot** | Không thay giá trị đã chốt hoặc dữ liệu kế toán |
| Bản sao không thể gộp ngay do ràng buộc tổ chức | **Contract test và change checklist** | Đánh dấu giới hạn, chủ sở hữu và việc cần đồng bộ trong mỗi thay đổi |

Đi từ **phạm vi thay đổi và hợp đồng** đến kỹ thuật, thay vì chọn `Extract Method` trước rồi mới tìm lý do.

### Liên hệ với các smell khác

- **Shotgun Surgery:** một thay đổi chính sách đòi hỏi sửa nhiều tệp. Duplicate Code là một nguyên nhân có thể có, nhưng không phải nguyên nhân duy nhất.
- **Large Class:** một lớp lớn chứa nhiều bản sao của quy tắc hoặc ôm quá nhiều trách nhiệm có thể làm bỏ sót nhánh.
- **Long Method:** mã lặp nằm giữa các hàm dài làm khó thấy chúng đang thực thi cùng chính sách.
- **Feature Envy:** việc gom logic về một helper có thể kéo theo truy cập trực tiếp quá nhiều state của đối tượng khác; cần kiểm tra quyền sở hữu trước khi chuyển.
- **Data Clumps / Long Parameter List:** nhiều đầu vào đi cùng nhau có thể cần một đối tượng tham số rõ nghĩa, nhưng đừng truyền toàn bộ entity lớn chỉ để dùng vài field.

## 11. Quy trình thực hành khi nhận yêu cầu sửa một quy tắc bị lặp

```mermaid
flowchart TD
    A["Nhận yêu cầu thay đổi"] --> B["Viết rõ quy tắc, mốc hiệu lực, hợp đồng"]
    B --> C["Tìm ứng viên clone và đường thực thi"]
    C --> D["Phân loại: phải cùng đổi hay cố ý khác?"]
    D --> E{"Có bằng chứng cùng chính sách?"}
    E -- "Chưa" --> F["Hỏi owner, đọc contract, bổ sung test/quan sát"]
    F --> D
    E -- "Có" --> G["Đánh giá rủi ro bỏ sót và test liên đường"]
    G --> H["Chọn sửa đồng bộ hoặc refactoring tập trung"]
    H --> I["Chạy unit + contract + integration theo vùng ảnh hưởng"]
    I --> J["Đối chiếu kết quả, cập nhật bản đồ và quyết định"]
```

Một quy trình có thể dùng trong pull request:

1. **Nêu thay đổi ở mức nghiệp vụ.** Ví dụ “Phí tăng từ 2% lên 3% cho đơn tạo từ một mốc UTC”, không chỉ “sửa hằng số”.
2. **Tìm tất cả ứng viên liên quan.** Tìm literal, tên chính sách, phép tính tương đương, các caller, job, event, adapter.
3. **Xác định quyền sở hữu.** Quy tắc do thành phần nào định nghĩa? Có nơi lưu snapshot lịch sử hay policy riêng không?
4. **Lập bản đồ những nơi *phải* đồng bộ.** Ghi rõ cả các nơi **cố ý khác** và nguồn bằng chứng.
5. **Đánh giá hậu quả của bỏ sót.** Xem tiền, trạng thái, lỗi, dữ liệu lưu, customer experience và khả năng phát hiện.
6. **Thêm test trước khi sửa.** Ưu tiên mốc hiệu lực, biên min/max, hai đường cùng nghĩa, side effect và contract.
7. **Chọn refactoring ít rủi ro nhất.** Tập trung phép tính thuần túy khi cùng chính sách; tách version nếu cần giữ lịch sử.
8. **Thay từng bước và đo lại.** Chạy test, kiểm tra khác biệt giữa quote và charge, so schema và các caller.
9. **Review phạm vi còn chưa chắc.** Nếu consumer ngoài repo chưa xác minh, ghi rõ thay vì suy đoán.
10. **Theo dõi hồi quy sau triển khai** bằng các chỉ số/quan sát mà hệ thống đã có, nếu thay đổi ảnh hưởng đường sản xuất quan trọng.

**Đừng thay một loạt literal giống nhau bằng tìm-kiếm-và-thay-thế rồi coi đó là refactoring hoàn tất.** Có thể các literal cùng ký hiệu nhưng khác ý nghĩa, hoặc cùng chính sách được viết bằng những biểu thức hoàn toàn khác.

## 12. Bài tập tình huống: phí hủy khóa học

Một nền tảng học trực tuyến có ba đường tính phí hủy:

```ts
// Luồng A: học viên tự hủy khóa học
function studentCancellationFee(
  paidAmountVnd: number,
  hoursBeforeStart: number
): number {
  return hoursBeforeStart >= 24
    ? 0
    : Math.round(paidAmountVnd * 0.10);
}

// Luồng B: nhân viên hỗ trợ hủy theo yêu cầu học viên
function supportCancellationFee(
  amountPaidVnd: number,
  hoursBeforeStart: number
): number {
  return hoursBeforeStart >= 24
    ? 0
    : Math.round(amountPaidVnd / 10);
}

// Luồng C: hệ thống tự hủy vì khóa học bị nhà cung cấp hủy
function providerCancellationFee(
  paidAmountVnd: number
): number {
  return 0;
}
```

Yêu cầu mới: **“Nếu học viên hủy trong vòng dưới 24 giờ trước khi khóa học bắt đầu, phí tăng từ 10% lên 15%; không đổi phí khi khóa học bị nhà cung cấp hủy.”** Đây là chính sách giả định để luyện tập, không phải quy định thực tế.

Hãy thực hiện:

1. **Phân loại duplicate code:** hai hàm nào có vẻ cùng ngữ nghĩa dù khác cú pháp? Hàm nào có kết quả bằng nhau trong một số trường hợp nhưng **không phải cùng chính sách**?
2. **Lập bản đồ nơi sửa:** ghi từng đường, chủ thể hủy, điều kiện áp dụng và người sở hữu quy tắc cần xác nhận.
3. **Đánh giá rủi ro:** điều gì xảy ra nếu chỉ sửa `studentCancellationFee`? Các test cũ có thể bỏ sót khi nào?
4. **Thiết kế ba test** giúp phát hiện luồng A/B phân kỳ, gồm trường hợp hủy trước mốc 24 giờ và trong mốc.
5. **Lập một phản ví dụ** khiến việc gom luôn cả luồng C vào một công thức tính chung là sai nghiệp vụ.
6. **Đề xuất refactoring nhỏ:** chỉ rõ dữ liệu đầu vào, hợp đồng và phương án giữ luồng C độc lập.

### Gợi ý đối chiếu

- A/B có thể là **trùng ngữ nghĩa**: `paidAmountVnd * 0.10` và `amountPaidVnd / 10` cho cùng kết quả theo giả định số tiền hợp lệ và cách làm tròn. Nhưng phải xác nhận quy trình hỗ trợ có được dùng **cùng chính sách** và cùng thời điểm ghi nhận hay không.
- C là hủy do **nhà cung cấp**; phí bằng 0 là một **quy tắc khác có chủ đích**, không phải “bản sao 0%” bắt buộc đổi sang 15%.
- Nếu chỉ sửa A, với `paidAmountVnd = 100_000` và `hoursBeforeStart = 12`, A trả `15_000` trong khi B còn `10_000`.
- Với `hoursBeforeStart = 30`, A/B đều trả `0`; một test chỉ xét hủy sớm hơn 24 giờ sẽ **không phát hiện việc bỏ sót**.
- Nên test tại **23, 24 và 25 giờ** theo hợp đồng, và ở số tiền có thể phân biệt 10% với 15%.
- Nếu A/B thật sự cùng chính sách, một hàm `calculateStudentCancellationFeeVnd` thuần túy có thể được hai đường gọi. Đầu vào nên có số tiền, thời điểm hoặc số giờ được xác nhận; không kéo toàn bộ ticket hỗ trợ vào hàm tính phí.
- C vẫn cần test riêng: nhà cung cấp hủy thì không thu phí theo chính sách giả định, kể cả thời điểm sát giờ bắt đầu.

## 13. Ghi nhớ

**Duplicate Code nguy hiểm nhất khi một quyết định nghiệp vụ có nhiều bản triển khai và không ai chắc những nơi nào phải đổi cùng nhau.** Rủi ro không chỉ là số dòng lặp mà là **sự phân kỳ sau thay đổi, chi phí tìm đủ nơi sửa và khả năng test bỏ lọt**.

Để đánh giá rủi ro “sửa một nơi nhưng bỏ sót nơi khác”, hãy:

- Nhận diện cả **trùng cú pháp** lẫn **trùng ngữ nghĩa**.
- Kiểm tra **cùng hợp đồng, cùng thời điểm áp dụng, cùng chủ sở hữu quy tắc** hay không.
- Lập bản đồ caller/consumer và phân loại nơi **phải đồng bộ** với nơi **cố ý khác**.
- Chọn test phát hiện phân kỳ ở **dữ liệu có khả năng phân biệt kết quả**, không chỉ trường hợp min/max che giấu khác biệt.
- Chọn refactoring theo bằng chứng: **tập trung chính sách khi cần cùng đổi; phiên bản hóa hoặc giữ riêng khi có lý do nghiệp vụ**.

Mục tiêu của refactoring là **giảm nguy cơ bỏ sót và bảo toàn hành vi đúng**, không phải đạt “không có dòng code nào trùng nhau” bằng mọi giá.
