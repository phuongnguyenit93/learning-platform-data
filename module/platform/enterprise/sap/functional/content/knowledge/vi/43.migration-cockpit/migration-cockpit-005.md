# Đọc cấu trúc mẫu và xác định dữ liệu bắt buộc theo từng cấp của đối tượng

## Mục tiêu và phạm vi

Trong **SAP_FUNCTIONAL**, tệp mẫu không chỉ là bảng để chép dữ liệu. Nó mô tả cách một đối tượng nghiệp vụ được phân thành các cấu trúc, cách các dòng liên kết với nhau và dữ liệu nào phải có để đối tượng được tạo đúng. Đọc sai cấu trúc có thể khiến tệp bị từ chối; nguy hiểm hơn, tệp có thể đi qua kiểm tra nhưng công nợ lại thuộc sai khách hàng.

Sau bài này, người học có thể:

- Nhận diện cấp gốc, cấp con, khóa liên kết và đơn vị của một dòng dữ liệu.
- Phân biệt cấu trúc bắt buộc, trường bắt buộc và yêu cầu phát sinh theo điều kiện.
- Lập ma trận yêu cầu từ mẫu đúng phiên bản, rồi kiểm tra tính đầy đủ, quan hệ và ý nghĩa nghiệp vụ.
- Thiết kế nhánh thử thiếu trường bắt buộc mà không làm mất dấu nguồn hoặc nạp trùng khoản mở.

Bài tập dùng nhánh **triển khai mới vào môi trường thử có thể đặt lại** của CD-09. Không dùng Migration Cockpit để nạp lại dữ liệu vào hệ thống vừa chuyển đổi bằng công cụ chuyển đổi hệ thống. Đây là hướng dẫn chuẩn bị và kiểm chứng, không phải yêu cầu thao tác trên SAP đang vận hành.

## 1. Bắt đầu bằng đúng mẫu, không bắt đầu bằng dữ liệu nguồn

Trước khi điền dữ liệu, lập một phiếu nhận diện:

| Thông tin cần ghi | Câu hỏi phải trả lời |
|---|---|
| Sản phẩm và phiên bản | SAP S/4HANA nào, Public Edition hay hệ thống riêng, phiên bản nội dung nào? |
| Phương án di chuyển | Đang dùng staging tables và tệp mẫu, hay một phương án khác? |
| Đối tượng | Tạo mới khách hàng, mở rộng khách hàng có sẵn hay nạp khoản mở? |
| Phạm vi tổ chức | Công ty, đơn vị mua, vùng bán hàng, nhà máy nào thuộc phạm vi? |
| Mẫu đang dùng | Tên tệp, thời điểm tải, dự án và đối tượng đã sinh tệp? |
| Thay đổi liên quan | Có thay đổi cấu hình, trường mở rộng hoặc nội dung đối tượng sau khi tải mẫu không? |

Không lấy mẫu của đối tượng gần giống để thay thế. Tạo mới đối tác và mở rộng cấp tổ chức của đối tác đã tồn tại là hai yêu cầu khác nhau. Cũng không biến mẫu khoản mở thành mẫu dữ liệu chủ bằng cách thêm vài cột.

SAP lưu ý rằng khi thay đổi trường mở rộng cho đối tượng Customer, dự án phải được cập nhật và phải tải, sử dụng mẫu mới. Vì vậy, bản đồ trường phải gắn với một phiên bản mẫu cụ thể, không chỉ với tên “Customer”. [SAP Help: Customer, phần Custom Fields](https://help.sap.com/docs/SAP_S4HANA_CLOUD/6b39bd1d0e5e4099a5b65d835c29c696/b251af240d9c41e9b9baf94603b9491a.html?locale=en-US&state=PRODUCTION&version=2608.500)

**Đầu ra của bước này:** một mẫu gốc giữ nguyên và một bản làm việc có mã phiên bản. Mọi kết luận về trường bắt buộc sau đó đều phải truy ngược được về mẫu này.

## 2. Đọc một đối tượng như một cây quan hệ

### 2.1. Cấu trúc không đồng nghĩa với một đối tượng độc lập

Một đối tượng có thể gồm nhiều cấu trúc. Với tệp XML dạng bảng tính, dữ liệu có thể nằm trên nhiều sheet. Với CSV, SAP cung cấp một tệp mẫu cho mỗi cấu trúc dữ liệu. Vì vậy, một tệp hoặc một sheet không nhất thiết chứa đủ một đối tượng. [SAP Help: Additional Information About CSV Template Files](https://help.sap.com/docs/SAP_S4HANA_CLOUD/d5699934e7004d048c4801b552f3b013/dcef0a3ca0334d469fd637a4865ba24b.html?locale=en-US&state=PRODUCTION&version=2608.500)

Ví dụ về Customer: tài liệu SAP xác định **General Data (S_CUST_GEN)** là cấu trúc gốc bắt buộc; dữ liệu cấp công ty và cấp bán hàng thuộc các cấu trúc riêng. Chỉ đưa một dòng vào dữ liệu chung không chứng minh khách hàng đã có đủ dữ liệu cho nghiệp vụ thu nợ của công ty đang xét. Cần đọc phần *Mapping Structure Hierarchy* và điều kiện của đúng đối tượng. [SAP Help: Customer, phần Mapping Structure Hierarchy](https://help.sap.com/docs/SAP_S4HANA_CLOUD/d5699934e7004d048c4801b552f3b013/b251af240d9c41e9b9baf94603b9491a.html?locale=en-US&q=business+partner+certificate+india)

### 2.2. Đơn vị của một dòng

Với mỗi cấu trúc, hãy viết một câu: **“Một dòng ở đây đại diện cho…”**

| Cấp minh họa | Một dòng đại diện cho | Khóa cần suy xét |
|---|---|---|
| Gốc | Một khách hàng nguồn | Khóa khách hàng nguồn |
| Con theo tổ chức | Một khách hàng trong một đơn vị tổ chức | Khóa khách hàng nguồn + khóa tổ chức |
| Chi tiết sâu hơn | Một mục chi tiết thuộc đúng dòng cha | Toàn bộ khóa cha + khóa phân biệt chi tiết |

Bảng trên là cách phân tích, không phải danh sách trường kỹ thuật áp dụng cho mọi mẫu SAP. Phải lấy tổ hợp khóa chính xác từ mẫu đang dùng.

Ví dụ khái niệm ba cấp của một đối tượng có đầu chứng từ, dòng và lịch giao:

```text
Đầu chứng từ:        DOC-01
  Dòng:             DOC-01 / 10
    Lịch giao:      DOC-01 / 10 / 1
    Lịch giao:      DOC-01 / 10 / 2
  Dòng:             DOC-01 / 20
    Lịch giao:      DOC-01 / 20 / 1
```

Số lịch giao “1” được phép xuất hiện ở hai dòng khác nhau nếu khóa đầy đủ khác nhau. Nhưng hai bản ghi cùng khóa `DOC-01 / 10 / 1` là trùng. Chỉ kiểm tra cột số lịch giao sẽ kết luận sai cả tính trùng lẫn quan hệ cha con.

### 2.3. Ba kiểm tra quan hệ bắt buộc phải tách riêng

1. **Duy nhất:** trong một cấu trúc, tổ hợp khóa đầy đủ có bị lặp không?
2. **Tồn tại cha:** mỗi dòng con có tìm được đúng một dòng cha bằng toàn bộ khóa tham chiếu không?
3. **Đủ con theo phạm vi:** mỗi dòng cha cần cấu trúc con nào để phục vụ nghiệp vụ đã chọn?

Một dòng con không có cha là dòng mồ côi. Ngược lại, một khách hàng có dữ liệu chung nhưng thiếu cấp công ty cần thiết có thể không mồ côi về mặt liên kết, song vẫn thiếu phạm vi sử dụng.

Cấp trong cây biểu thị quan hệ dữ liệu, không tự nó quyết định thứ tự tải tất cả các đối tượng. Thứ tự dữ liệu chủ, dữ liệu tham chiếu và khoản mở phải được lập riêng theo tài liệu phụ thuộc của phương án di chuyển.

## 3. “Bắt buộc” có nhiều lớp

### 3.1. Bắt buộc ở cấp cấu trúc

Cấu trúc được đánh dấu bắt buộc phải được cung cấp theo quy tắc của đối tượng. Với cấu trúc tùy chọn, có thể không phát sinh dòng nào nếu không thuộc phạm vi.

Nhưng khi đã sử dụng một dòng ở cấu trúc tùy chọn, các khóa và trường bắt buộc của dòng đó vẫn phải hợp lệ. “Sheet tùy chọn” không có nghĩa là được tạo một dòng chỉ có vài ô bất kỳ.

### 3.2. Bắt buộc ở cấp trường

Trong mẫu CSV, SAP dùng `(*)` để chỉ trường bắt buộc và `(k/*)` cho trường khóa bắt buộc. Các khóa luôn bắt buộc. Thông tin kiểu dữ liệu và độ dài được xem trong màn hình bảng của đối tượng di chuyển. Với XML, đọc phần hướng dẫn và trợ giúp trường của chính mẫu; không chỉ dựa vào màu ô hoặc kinh nghiệm từ phiên bản khác. [SAP Help: Quy ước trường trong mẫu CSV](https://help.sap.com/docs/SAP_S4HANA_CLOUD/d5699934e7004d048c4801b552f3b013/dcef0a3ca0334d469fd637a4865ba24b.html?locale=en-US&state=PRODUCTION&version=2608.500)

“Có giá trị” mới là điều kiện đầu tiên. Một mã sai miền giá trị, quá độ dài hoặc tham chiếu sai tổ chức vẫn không đạt.

### 3.3. Bắt buộc theo điều kiện và cấu hình

Có những yêu cầu chỉ phát sinh khi chọn một loại đối tượng, cấp tổ chức hoặc tính năng. Tách các quy tắc thành dạng có thể kiểm tra:

```text
Nếu dòng thuộc phạm vi P
thì cấu trúc C phải hiện diện;
nếu tạo dòng của C
thì các khóa K và trường M của C phải có giá trị hợp lệ.
```

Ví dụ về sự phụ thuộc cấu hình: tài liệu tài sản của SAP giải thích trạng thái trường có thể phụ thuộc lớp tài sản và bố cục màn hình. Một trường có thể bắt buộc, tùy chọn, ẩn hoặc chỉ đọc. Không giải quyết lỗi bằng cách điền tất cả các trường nhìn thấy. [SAP Help: Fixed asset - Master data, phần Available Fields per Asset Class](https://help.sap.com/docs/SAP_S4HANA_CLOUD/d5699934e7004d048c4801b552f3b013/079bbe8febe54fe99d56ce5c16cdce73.html)

### 3.4. Bắt buộc để nghiệp vụ đúng

Có thông tin quan trọng với đối chiếu dù không phải cột bắt buộc của một mẫu cụ thể: mã chứng từ nguồn để truy vết, khách hàng sở hữu khoản nợ, ngày đến hạn cần bảo toàn.

Không được bỏ ngày hạn khỏi đối chiếu chỉ vì mẫu sử dụng điều khoản thanh toán và ngày cơ sở để xác định hạn. Phải chứng minh kết quả ngày hạn ở đích đúng; không mặc định có thể nhập trực tiếp ngày hạn vào bất kỳ trường ngày nào.

## 4. Lập ma trận yêu cầu trước khi điền mẫu

Mỗi dòng của ma trận mô tả một quy tắc, không chỉ chép lại tên cột.

| Thuộc tính | Nội dung cần ghi |
|---|---|
| Cấu trúc và cấp | Tên hiển thị, tên kỹ thuật, cha trực tiếp |
| Ý nghĩa một dòng | Đối tượng nghiệp vụ được dòng biểu diễn |
| Khóa đầy đủ | Khóa riêng và các thành phần khóa cha được mang xuống |
| Mức yêu cầu | Bắt buộc vô điều kiện, có điều kiện, tùy chọn, không được nhập |
| Điều kiện kích hoạt | Loại đối tượng, cấp tổ chức, tính năng hoặc cấu hình liên quan |
| Trường và định dạng | Tên kỹ thuật, kiểu, độ dài, đơn vị, tiền tệ, quy tắc ngày |
| Nguồn giá trị | Cột nguồn, bảng ánh xạ hoặc giá trị mặc định đã phê duyệt |
| Kiểm tra | Quy tắc hợp lệ, liên kết, đối chiếu số lượng và nghiệp vụ |
| Bằng chứng | Phiên bản mẫu, mục tài liệu, người xác nhận |

Ba điểm dễ bị bỏ sót:

- **Khóa văn bản:** giữ nguyên dấu, phần tiền tố và số 0 có ý nghĩa. Không dùng phép rút gọn “phần sau dấu gạch” nếu chưa chứng minh tính duy nhất.
- **Giá trị rỗng:** không thay ô rỗng bằng 0, dấu gạch ngang hoặc chữ “N/A” nếu định nghĩa trường không cho phép. Một số 0 hợp lệ và một giá trị chưa biết là hai tình trạng khác nhau.
- **Đơn vị:** 80 triệu đồng trong báo cáo bài tập là 80.000.000 VND, không phải 80 VND. Biểu diễn chuỗi trong tệp phải theo quy tắc của mẫu; không chép dấu phân cách trình bày vào dữ liệu một cách máy móc.

Không sửa tiêu đề kỹ thuật, thứ tự hoặc cấu trúc mẫu để ép dữ liệu nguồn vừa khít. Nếu mẫu không hỗ trợ nội dung cần di chuyển, ghi nhận khoảng trống và xác nhận giải pháp của đối tượng; không tự sáng tạo một cột rồi coi cột đó sẽ được xử lý.

## 5. Kiểm tra theo từng lớp, không chỉ tìm ô trống

| Lớp kiểm tra | Câu hỏi | Ví dụ lỗi |
|---|---|---|
| Cấu trúc | Đủ cấu trúc và đúng khuôn mẫu chưa? | Chép dữ liệu vào nhầm sheet |
| Giá trị trường | Đúng kiểu, độ dài, miền giá trị chưa? | Mã bị cắt, ngày không hợp lệ |
| Khóa | Duy nhất và đủ mọi thành phần chưa? | Hai khách hàng cùng bị rút về khóa 09 |
| Quan hệ | Con có đúng cha và tổ chức không? | Dữ liệu công ty của B gắn vào A |
| Phụ thuộc | Dữ liệu được tham chiếu đã sẵn sàng chưa? | Khoản mở tham chiếu khách hàng bị từ chối |
| Nghiệp vụ | Đúng chủ thể, tiền tệ, hạn, tài khoản chưa? | Tổng phải thu đúng nhưng sai khách hàng |

Với staging tables, việc có dữ liệu trong bảng trung gian chưa chứng minh đối tượng đã được tạo thành công trong ứng dụng đích. SAP mô tả tệp mẫu là một cách đưa dữ liệu vào staging tables; cần phân biệt bước nhận dữ liệu này với kết quả di chuyển nghiệp vụ. [SAP Help: Transferring Data to Staging Tables](https://help.sap.com/docs/SAP_S4HANA_CLOUD/d5699934e7004d048c4801b552f3b013/47082e0d2baf40f5854f429dea179706.html?locale=en-US&q=automatic&state=PRODUCTION&version=2608.500)

Vì vậy, biên bản phải phân biệt: kiểm tra tệp, kiểm tra/mô phỏng đối tượng và đối chiếu dữ liệu đã tạo. Không ghi chung mọi trạng thái thành “nạp thành công”.

## 6. Thực hành CD-09: cấu trúc đúng chưa đủ để ánh xạ đúng

### 6.1. Đề bài

Công ty CT09 dùng VND, chốt nguồn lúc **20:00 ngày 30/09/2026, giờ Việt Nam**. Bài này chỉ sử dụng nhánh khách hàng và phải thu. Các giá trị trong bảng tính bằng **triệu đồng**:

| Khoản nguồn | Khách hàng nguồn | Đối tác đích đúng | Giá trị | Ngày đến hạn |
|---|---|---|---:|---|
| AR-01 | A-09 | BP-A | 80 | 25/09/2026, đã quá hạn |
| AR-02 | B-09 | BP-B | 50 | 12/10/2026, chưa đến hạn |

Ở R1, bước chuẩn hóa rút A-09 và B-09 thành cùng khóa `09`. Sau đó bảng ánh xạ được sửa tay nhưng ghép AR-01 sang BP-B và AR-02 sang BP-A. Kết quả vẫn có hai khoản, tổng 130, sổ cái vẫn cân.

**Quy ước mô hình thực hành:** các tên dưới đây là nhãn logic để luyện đọc cấu trúc, không phải tiêu đề nhập trực tiếp vào mẫu SAP.

| Cấu trúc logic | Khóa | Quy tắc thực hành |
|---|---|---|
| KH_GOC | KH_NGUON | KH_NGUON và TEN_KH bắt buộc; A-09 có tên Khách A-09, B-09 có tên Khách B-09 |
| KH_TO_CHUC | KH_NGUON + TO_CHUC | Có một dòng cho mỗi khách hàng trong phạm vi CT09; TO_CHUC phải được đối chiếu với mã tổ chức thực tế khi lập tệp |
| KHOAN_MO | KHOAN_NGUON | Mỗi AR-01, AR-02 đúng một dòng; giữ liên hệ với KH_NGUON, giá trị VND và dữ kiện xác định ngày hạn |

KHOAN_MO là đối tượng phụ thuộc trong mô hình học tập, **không phải sheet con mặc định của mẫu Customer**. BP-A và BP-B là nhãn đích của tình huống; không mặc định đây là giá trị phải nhập vào trường số khách hàng khi đích dùng cấp số nội bộ.

Thực hiện trên giấy hoặc bảng kiểm:

1. Vẽ quan hệ giữa KH_GOC và KH_TO_CHUC; vẽ riêng phụ thuộc từ khoản mở đến khách hàng.
2. Lập bốn quy tắc phát hiện: khóa gốc trùng, dòng con không có cha, thiếu tên khách hàng và khoản mở tham chiếu sai khách hàng.
3. Chỉ ra kiểm tra nào phát hiện bước rút khóa về 09, và kiểm tra nào phát hiện bảng ánh xạ bị hoán đổi sau khi khóa đã được sửa.
4. Lập bảng chênh lệch R1 theo từng đối tác, dùng quy ước **đích trừ nguồn**.
5. Trong **nhánh thử riêng**, giữ nguyên khóa B-09 nhưng bỏ TEN_KH ở KH_GOC. Dự kiến kết quả và thứ tự xử lý lại. Nếu thử trong môi trường SAP được phép, chỉ thay bằng một trường thật sau khi đã xác nhận nó bắt buộc trong mẫu và cấu hình đang dùng.
6. Nêu bằng chứng cần giữ trước khi chuẩn bị R2.

Không có dung sai cho sai khóa, sai số lượng hoặc sai tiền trên bất kỳ khoản mở nào của bài thử. Không lấy giao dịch phát sinh sau chốt để làm cho số dư có vẻ khớp.

### 6.2. Tự đối chiếu

**Quan hệ đúng:**

```text
A-09 ──> dữ liệu tổ chức của A-09 trong phạm vi CT09
B-09 ──> dữ liệu tổ chức của B-09 trong phạm vi CT09

AR-01 ──tham chiếu──> A-09 ──ánh xạ──> BP-A
AR-02 ──tham chiếu──> B-09 ──ánh xạ──> BP-B
```

Không dùng thứ tự dòng để nối: “dòng thứ nhất” không phải khóa. Cũng không dùng AR-01 thay cho khóa khách hàng A-09; đây là hai loại định danh khác nhau.

**Hai lớp lỗi khác nhau:**

- A-09 và B-09 cùng thành 09: kiểm tra tính duy nhất của khóa sau chuẩn hóa phải dừng ngay trước khi ghép dữ liệu.
- Khóa đã được khôi phục nhưng AR-01 trỏ BP-B: mọi trường có thể đã đủ và các đối tác đều tồn tại. Chỉ kiểm tra liên hệ nguồn–đích và chủ thể khoản nợ mới phát hiện được. Khóa không trùng không đồng nghĩa ánh xạ đúng.

**Chênh lệch R1:**

| Đối tác | Số đúng theo nguồn | Số R1 ở đích | Đích trừ nguồn |
|---|---:|---:|---:|
| BP-A | 80 | 50 | -30 |
| BP-B | 50 | 80 | +30 |
| Tổng | 130 | 130 | 0 |

AR-01 là khoản quá hạn nhưng đang nằm ở BP-B. Báo cáo tổng 130 và sổ cái cân không đủ điều kiện ký công nợ.

**Nhánh thiếu trường bắt buộc:**

Trong mô hình học tập, dòng B-09 không đạt quy tắc TEN_KH. Không tự gộp B-09 với A-09, không điền tên A vào B và không bỏ AR-02 khỏi đối chiếu để che lỗi. Khi kiểm chứng bằng công cụ thật, ghi rõ lỗi được phát hiện ở bước nào và phạm vi nào bị từ chối; không đoán rằng toàn bộ tệp hoặc chỉ một dòng chắc chắn có cùng cách xử lý ở mọi phiên bản.

Trình tự kiểm tra lại là:

1. Giữ bằng chứng lỗi, xác định đối tượng nào chưa tạo và đối tượng nào đã tạo.
2. Bổ sung dữ liệu đúng cho B-09 ở nguồn chuẩn bị, giữ nguyên khóa và quan hệ.
3. Hoàn tất dữ liệu chủ cùng cấp tổ chức cần dùng, kiểm tra kết quả đích.
4. Chỉ sau đó xử lý khoản mở phụ thuộc còn thiếu theo cơ chế được hỗ trợ.
5. Kiểm tra mỗi khoản nguồn vẫn có đúng một bản ghi nghiệp vụ; không nạp lại mù quáng những khoản đã thành công.

**Chuẩn bị R2:** giữ nhật ký R1, đánh dấu cả hai dòng sai và sửa bảng ánh xạ có người kiểm tra. Dùng thủ tục đặt lại hoặc đảo hợp lệ của môi trường thử trước khi chạy lại; không nạp chồng thêm hai khoản. Chạy lại cùng đầu vào phải giữ đúng một dòng cho từng khóa nguồn.

## 7. Hồ sơ bàn giao từ người chuẩn bị mẫu

Gói bàn giao tối thiểu gồm:

- Mẫu gốc, bản làm việc và phiên bản ma trận yêu cầu.
- Sơ đồ cấu trúc, tổ hợp khóa và danh sách đối tượng phụ thuộc.
- Bảng ánh xạ nguồn–đích còn nguyên A-09, B-09, AR-01 và AR-02.
- Danh sách trường bắt buộc theo từng cấu trúc, điều kiện áp dụng và nguồn giá trị.
- Báo cáo thiếu trường, trùng khóa, dòng mồ côi, lỗi tham chiếu và cách xử lý.
- Mã lượt chạy, thời điểm, người thực hiện, người kiểm tra, kết quả trước/sau sửa.
- Đối chiếu công nợ theo đối tác, chứng từ, ngày hạn và tài khoản để trưởng tài chính xem xét.

Với ảnh chốt 20:00, không cộng đơn ngoại tuyến OFF-09 phát sinh lúc 21:55. Nếu có thử thu tiền trong bản sao sau R2, kết quả đó cũng phải tách khỏi hồ sơ số dư lúc chốt. Phê duyệt mẫu đúng không thay cho quyết định đưa hệ thống trở lại phục vụ.

## Kết luận

Đọc mẫu theo thứ tự: **đối tượng và phiên bản → cây cấu trúc → khóa đầy đủ → yêu cầu theo từng cấp → điều kiện nghiệp vụ → đối chiếu nguồn–đích**. Tệp có đủ ô bắt buộc chỉ chứng minh một phần tính hợp lệ. Trong CD-09, bài kiểm tra quyết định là AR-01 vẫn thuộc A-09/BP-A và AR-02 vẫn thuộc B-09/BP-B, đúng tiền, đúng ngày hạn và không bị nạp trùng.

