# Kiểm tra việc truyền biến và bộ lọc tới truy vấn SAP

> **Trọng tâm bài học:** Lần theo lựa chọn của người xem tới giá trị có hiệu lực trong truy vấn SAP, rồi chứng minh đúng tập chứng từ và đúng phép tính ở nơi tiêu thụ. **Nguyên tắc cốt lõi:** Chốt hợp đồng đầu vào, cùng snapshot và danh tính; kiểm riêng việc truyền biến với tính đúng đầu ra, vì tổng tiền khớp sau lọc local chưa chứng minh biến đã tới nguồn.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt biến nguồn, filter có thể được đẩy về nguồn và bộ lọc sau tải của công cụ tiêu thụ.
2. Lập hợp đồng tên kỹ thuật, kiểu, số lượng giá trị, default và cách xử lý thiếu hoặc member chưa gán cho từng đầu vào.
3. Thiết kế các ca đơn trị, đa trị, khoảng và đầu vào không hợp lệ, giữ mỗi ca độc lập.
4. Tính tập khóa, số dòng/chứng từ và NET/COST theo đúng năm, kỳ, currency, trạng thái và snapshot của fixture.
5. Đối chiếu giá trị yêu cầu, hiển thị, truyền và có hiệu lực; dùng tỷ trọng phụ thuộc tập chọn để phân biệt NARROW với WIDE rồi lọc local.
6. Lập kết luận có giới hạn cho đúng đường Import, DirectQuery hoặc add-in và đúng phạm vi quyền đã được phê duyệt.

Một bảng Excel hoặc biểu đồ BI đổi số sau khi chọn công ty chưa chứng minh rằng giá trị công ty đã đến truy vấn SAP. Có thể truy vấn đã tải nhiều công ty, rồi công cụ ngoài mới bỏ bớt các dòng. Với một số tiền cộng được, hai cách có thể cho cùng ô tổng; với tỷ trọng tính tại nguồn, khóa ngày, kỳ tài chính hoặc biến dùng trong công thức, chúng có thể trả những kết quả khác nhau.

Bài này thuộc chương **Excel và BI ngoài SAP** của **SAP Data Analytics**. Mục tiêu là lập bằng chứng từ lựa chọn của người xem đến giá trị có hiệu lực tại nguồn, rồi đối chiếu đầu ra bằng khóa và số kiểm soát. Đây là bước cần thiết khi đưa dữ liệu từ chứng từ SAP qua BW/4HANA, HANA, Datasphere hoặc một giao diện được hỗ trợ sang Excel và công cụ BI; không phải bài hướng dẫn tự mở quyền hay truy cập bảng nội bộ của SAP.

> **Phạm vi thực hành:** Mọi mã truy vấn, chứng từ, người dùng và con số trong bài là giả lập. Mã JavaScript và Power Query M bên dưới chỉ xử lý hằng số trong bộ nhớ, không mở kết nối hay gọi SAP. Các kết quả là kỳ vọng được tính từ fixture, không phải log đã chạy trên SAP, Excel, gateway hoặc Power BI service. Với hệ thống thật, chỉ kiểm tra trong sandbox và theo quyền đã được phê duyệt.

## 1. Theo một lựa chọn qua bốn tầng

### 1.1. Đừng dùng chung từ “filter” cho mọi thứ

| Tầng | Câu hỏi phải trả lời | Bằng chứng có ích | Điều chưa thể suy ra |
|---|---|---|---|
| Giao diện người xem | Người xem chọn gì, trên bảng hoặc nguồn nào? | ID thành viên, giá trị nhập, phạm vi prompt, trạng thái Apply | Giá trị đã được gửi hay còn chờ áp dụng |
| Cấu hình truy vấn của công cụ ngoài | Lựa chọn được ánh xạ sang biến hoặc phép lọc nào? | Tên kỹ thuật, bước biến đổi, giá trị tham số đã chuẩn hóa | Backend chắc chắn đã dùng đúng giá trị |
| Truy vấn tại SAP | Giá trị nào có hiệu lực khi đọc và tính số? | Ngữ cảnh thực thi hoặc bằng chứng do chủ truy vấn cung cấp, kèm mã lượt chạy | Mọi số sau đó giữ nguyên ngữ nghĩa |
| Bảng hoặc mô hình tiêu thụ | Có lọc, tính lại hay dùng dữ liệu cũ sau khi nhận không? | Tập khóa, số nhóm, measure, bộ lọc còn lại và mốc làm mới | Hai kết quả là cùng một phép tính chỉ vì cùng nhãn |

Một bộ lọc có thể được đẩy về nguồn trong một đường chạy nhưng được xử lý phía công cụ trong đường chạy khác. Không phân loại chỉ theo vị trí nút trên màn hình. Phải xác định thao tác cuối cùng được thực hiện ở đâu và trên tập dữ liệu ở cấp chi tiết nào.

Microsoft mô tả rằng các biến gắn với hạn chế characteristic của BW query có thể xuất hiện như tham số trong Navigator; lọc bằng các giá trị tham số được xử lý tại BW. Mặt khác, không phải mọi phép lọc thêm trong Power Query đều được đưa vào truy vấn nguồn. Xem [Navigate the query objects](https://learn.microsoft.com/en-us/power-query/connectors/sap-bw/navigate-query-objects) và [Transform and filter an SAP BW data set](https://learn.microsoft.com/en-us/power-query/connectors/sap-bw/transform-filter-sap-bw-data). Đây là hành vi cần kiểm chứng theo connector và chế độ cụ thể, không phải quy tắc rằng “mọi filter cột đều local”.

### 1.2. Biến SAP không chỉ là điều kiện chọn dòng

Một characteristic variable có thể giới hạn công ty hoặc kỳ. Một biến khác có thể tham gia chọn hierarchy, ngày hiệu lực hoặc công thức. Với HANA, input parameter có thể cung cấp đầu vào cho logic bên trong calculation view; nó không đồng nghĩa với một điều kiện `WHERE` trên cột đầu ra. SAP giải thích mục đích này trong [Implementing Input Parameters](https://learning.sap.com/courses/developing-data-models-with-sap-hana-cloud/implementing-input-parameters_d9107a0d-57a2-46a9-9d9c-97136a4ab3a6).

Vì thế, thay một biến bằng bộ lọc cột chỉ được chấp nhận sau khi chứng minh tương đương cho đúng mô hình và measure. Ví dụ, lọc currency đầu ra thành USD không tự thực hiện phép quy đổi sang USD; lọc ngày hiển thị không tự thay ngày dùng để tra tỷ giá. Bài thực hành chọn một trường hợp đơn giản hơn: biến công ty ảnh hưởng tập dòng và mẫu số của một tỷ trọng tại nguồn.

### 1.3. Luồng bằng chứng

```mermaid
flowchart TD
    A["Chốt câu hỏi, query, danh tính và snapshot"] --> B["Ghi ID cùng ý nghĩa từng biến"]
    B --> C["Nhập một ca kiểm tra trên đúng nguồn"]
    C --> D["Xác nhận Apply và lượt thực thi tương ứng"]
    D --> E["Đọc giá trị có hiệu lực bằng bằng chứng được phép"]
    E --> F["Đối chiếu khóa, số kiểm soát và measure nguồn"]
    F --> G["Kiểm bộ lọc và tính toán sau tải"]
    G --> H{"Cùng ngữ cảnh và khớp kỳ vọng?"}
    H -->|"Có"| I["Ghi kết luận cho ca và đường đọc đã kiểm"]
    H -->|"Không"| J["Giữ ngoại lệ, chưa quy lỗi cho nguồn"]
    J --> K["Chỉnh đúng cấu hình được phê duyệt rồi thử lại"]
```

Luồng này không yêu cầu người xem mở công cụ giám sát backend. Nếu bằng chứng cần quyền quản trị, người kiểm thử nhận bản trích tối thiểu đã được chủ hệ thống cho phép. Không bật trace diện rộng, thu dữ liệu của người khác hoặc thay quyền chỉ để hoàn thành một ô trong biên bản.

## 2. Lập hợp đồng đầu vào trước khi thao tác

### 2.1. Bốn giá trị của cùng một biến

Với mỗi biến, ghi riêng:

1. **Giá trị được yêu cầu:** người dùng muốn A100, năm 2026, kỳ 011.
2. **Giá trị hiển thị:** hộp chọn đang hiện nhãn “Công ty miền Bắc” hoặc A100.
3. **Giá trị được truyền:** công cụ ánh xạ một ID thành viên hoặc một cấu trúc lựa chọn vào yêu cầu nguồn.
4. **Giá trị có hiệu lực:** nguồn thực sự tính theo A100/2026/011 sau default, mapping và các quy tắc xử lý biến đã xác nhận.

Bốn giá trị có thể khác nhau. Một hộp chọn chỉ chứng minh tầng thứ hai. Một đoạn M có giá trị A100 là bằng chứng cấu hình, nhưng chưa chứng minh lượt refresh đang xem đã chạy bằng cấu hình đó. Đầu ra đúng một lần cũng không chứng minh đã loại bỏ các cấu hình cũ ở mọi đường gọi.

### 2.2. Mẫu hợp đồng cho một trường

| Thuộc tính | Ví dụ học tập | Vì sao cần ghi |
|---|---|---|
| Nguồn và phiên bản | `Q_SYN_FILTER_DIAG`, mô hình `v1`, snapshot `S1` | Tránh kiểm nhầm một query trùng mô tả |
| Tên kỹ thuật | `V_COMPANY` | Nhãn có thể được dịch hoặc sửa |
| Đối tượng bị hạn chế | Công ty trong tập dòng đầu vào | Tránh ánh xạ sang cột mô tả hoặc công ty ở nguồn khác |
| Kiểu và mã | Chuỗi A100, không phải số thứ tự trên danh sách | Giữ nguyên mã và phần khóa ghép |
| Số lượng giá trị | Nhiều giá trị đơn, không mặc định hỗ trợ mọi toán tử | Một ô văn bản chưa chắc là một danh sách |
| Bắt buộc hoặc tùy chọn | Phải có ít nhất một công ty | Phân biệt thiếu đầu vào với yêu cầu đọc tất cả |
| Default | Không có với `V_COMPANY` trong fixture | Không tự coi giá trị cũ là default nguồn |
| Quy tắc giá trị rỗng | Từ chối danh sách rỗng | Ngăn vô tình mở rộng phạm vi |
| Vai trò trong công thức | Quyết định tập chọn dùng làm mẫu số tỷ trọng | Cùng net có thể đi với tỷ trọng khác |
| Phạm vi được phép | U_AB chỉ có A100 và B200 | Biến không thay thế kiểm soát truy cập |
| Bằng chứng | Mã ca, lượt làm mới, giá trị có hiệu lực, output | Cho phép nối cấu hình với đúng kết quả |

Trong SAP BW, đặc tính của biến được định nghĩa tại nguồn. Các loại giá trị đơn, nhiều giá trị đơn, khoảng và selection option không phải bốn cách gõ tự do có thể dùng thay nhau ở mọi connector. SAP cũng phân biệt initial member `#` với việc không nhập giá trị. Xem [Specifying Details of Variables](https://learning.sap.com/courses/creating-queries-in-sap-bw-4hana/specifying-details-of-variables_f26146d8-cf1a-46db-a628-834f49738b96). Khi một kiểu lựa chọn không được đường kết nối hỗ trợ, ghi nhận giới hạn; không tự đổi nó thành truy vấn rộng rồi chỉ ẩn dữ liệu.

### 2.3. Giá trị mặc định của biến khác default filter của query

Hai phát biểu sau không giống nhau:

- Biến kỳ có default 011 và một lượt chạy đã xác nhận giá trị có hiệu lực là 011.
- Một công cụ SAP tự áp dụng default filter của BEx query khi mở báo cáo.

Microsoft nêu rõ rằng default filter của BEx query được BEx Analyzer áp dụng không được phơi bày và áp dụng mặc định tương đương qua Power Query. Đọc đúng mục **Default filter** trong [Implementation details](https://learn.microsoft.com/en-us/power-query/connectors/sap-bw/implementation-details). Do đó, không lấy ảnh một báo cáo SAP đang ở kỳ 011 làm bằng chứng rằng kết nối ngoài cũng tự dùng kỳ đó.

Khi một biến có default động theo ngày hoặc theo xử lý tại nguồn, biên bản ghi cả quy tắc được xác nhận lẫn giá trị đã giải ra cho lượt chạy. Không đổi ngày hệ thống, sửa exit hoặc thay default sản xuất để tạo một ca kiểm thử. Nếu cần kiểm chứng logic nguồn đặc thù, chuyển yêu cầu cho chủ query trong sandbox.

## 3. Fixture: mười lăm dòng giúp phân biệt các lỗi

### 3.1. Hợp đồng dữ liệu giả lập

Nguồn học tập có tên `Q_SYN_FILTER_DIAG`, không phải tên đối tượng SAP có thật. Mỗi dòng là một dòng chứng từ phân tích; tất cả thuộc hệ nguồn SYN, client 100 và snapshot S1. Khóa dòng đầy đủ là `(SOURCE, CLIENT, COMPANY, FISCAL_YEAR, DOCUMENT, ITEM)`. `ID` L01–L15 chỉ là tên ngắn để đối chiếu trong bài. Khóa chứng từ bỏ thành phần ITEM.

`NET` và `COST` là số tiền có dấu cùng currency của dòng. `MARGIN = NET - COST`; tỷ lệ biên của một tập bằng tổng MARGIN chia tổng NET, không phải trung bình tỷ lệ từng dòng. Dòng âm được giữ, dòng 0 là dòng hợp lệ và DRAFT không nằm trong phạm vi báo cáo chính. Currency không được cộng chéo.

Để minh họa khóa và nhãn, A100/C01 và A100/C03 cùng có mô tả **An Phú**. B200/C01 là khách hàng trong phạm vi B200, không được tự coi là cùng một khách hàng có khóa toàn cục với A100/C01. Trường CUSTOMER của L04 thực sự chưa được gán; bảng dùng ký hiệu `∅` để trình bày, không dùng chuỗi rỗng thay mã hợp lệ.

| ID | COMPANY | FY | PERIOD | POSTING_DATE | DOC/ITEM | CUSTOMER | CUSTOMER_TEXT | NET | COST | CUR | STATUS |
|---|---|---:|---|---|---|---|---|---:|---:|---|---|
| L01 | A100 | 2026 | 011 | 2026-11-01 | D001/10 | C01 | An Phú | 100 | 60 | USD | POSTED |
| L02 | A100 | 2026 | 011 | 2026-11-30 | D001/20 | C02 | Bình Minh | 200 | 140 | USD | POSTED |
| L03 | A100 | 2026 | 011 | 2026-11-15 | D002/10 | C01 | An Phú | -20 | -12 | USD | POSTED |
| L04 | A100 | 2026 | 011 | 2026-11-20 | D003/10 | ∅ | Chưa gán | 0 | 0 | USD | POSTED |
| L05 | A100 | 2026 | 012 | 2026-12-01 | D004/10 | C03 | An Phú | 500 | 300 | USD | POSTED |
| L06 | A100 | 2026 | 012 | 2026-12-31 | D005/10 | C02 | Bình Minh | 100 | 90 | USD | POSTED |
| L07 | B200 | 2026 | 011 | 2026-11-01 | D006/10 | C01 | An Phú B | 300 | 180 | USD | POSTED |
| L08 | B200 | 2026 | 011 | 2026-11-30 | D007/10 | C04 | Đại An | 100 | 80 | USD | POSTED |
| L09 | B200 | 2026 | 012 | 2026-12-31 | D008/10 | C04 | Đại An | -50 | -40 | USD | POSTED |
| L10 | C300 | 2026 | 011 | 2026-11-15 | D009/10 | C05 | Nam Sơn | 900 | 450 | USD | POSTED |
| L11 | A100 | 2025 | 011 | 2025-11-30 | D010/10 | C01 | An Phú | 700 | 400 | USD | POSTED |
| L12 | A100 | 2026 | 011 | 2026-11-25 | D011/10 | C02 | Bình Minh | 50 | 30 | EUR | POSTED |
| L13 | A100 | 2026 | 011 | 2026-11-28 | D012/10 | C01 | An Phú | 40 | 25 | USD | DRAFT |
| L14 | A100 | 2026 | 010 | 2026-10-31 | D013/10 | C01 | An Phú | 60 | 36 | USD | POSTED |
| L15 | A100 | 2026 | 013 | 2026-12-31 | D014/10 | C01 | An Phú | 80 | 50 | USD | POSTED |

Kỳ 013 là kỳ đặc biệt theo **quy ước riêng của fixture** và có ngày ghi sổ trùng một số dòng kỳ 012. Không suy rằng mọi hệ SAP đều cấu hình như vậy. Dữ kiện này giúp nhận ra sai lầm đổi điều kiện kỳ tài chính thành lọc tháng dương lịch.

Snapshot S2 là một bản sao **đầy đủ** của S1, chỉ thay NET/COST của L02 từ 200/140 thành 220/154. Không nối S2 vào S1 rồi cộng cả hai; đó là hai ảnh chụp độc lập. Tên S1/S2 là nhãn học tập, không mô tả một chức năng time travel tự có của BW hoặc HANA.

### 3.2. Hợp đồng biến của case

Danh tính thử nghiệm U_AB đã được phê duyệt cho A100 và B200. Trong mô phỏng này, yêu cầu công ty ngoài hai mã đó bị từ chối trước khi trả dữ liệu. Đây là chính sách của case, không phải mô tả rằng mọi query SAP đều báo cùng một lỗi khi chọn ngoài quyền.

| Đầu vào của fixture | Hợp đồng trong bài | Ca cơ sở |
|---|---|---|
| `V_COMPANY` | Danh sách mã công ty không rỗng; thuộc phạm vi U_AB | A100 |
| `V_YEAR` | Một năm tài chính bắt buộc, phải là số nguyên | 2026 |
| `V_PERIOD` | Danh sách kỳ ba chữ số từ 001 đến 016; khi **bỏ hẳn đầu vào** dùng default 011 của fixture | 011 |
| `V_CURRENCY` | Một currency bắt buộc, không quy đổi tiền | USD |
| `V_CUSTOMER` | Không áp hạn chế nếu bỏ hẳn; nếu truyền thì danh sách khóa ghép không rỗng | Bỏ hẳn |
| `STATUS` | Hạn chế cố định POSTED trong mô phỏng | POSTED |
| Snapshot | Tham số của bộ kiểm chứng, không phải prompt SAP chuẩn | S1 |

Với `V_CUSTOMER`, khóa học tập `A100:C01` gồm công ty và mã khách hàng; `A100:#` biểu diễn thành viên chưa gán trong mô phỏng. Dấu hai chấm **không phải cú pháp member unique name của SAP BW**. Một connector thật phải dùng ID và biểu diễn từ metadata/value help tương ứng, không ghép chuỗi theo ví dụ này.

Trong hợp đồng kiểm thử, truyền `null`, chuỗi rỗng hoặc danh sách rỗng cho biến kỳ là đầu vào không hợp lệ, không có nghĩa “tất cả kỳ”. Muốn lấy 011 và 012 phải truyền hai giá trị đã xác nhận. Khoảng 011–013 gồm 011, 012, 013; danh sách hai điểm 011 và 013 không bao gồm 012. Đây là khác biệt nghiệp vụ cần kiểm rõ ngay cả khi giao diện trình bày cả hai kiểu trong một ô.

### 3.3. Đường cơ sở có thể tính bằng tay

Ca cơ sở chỉ giữ L01–L04:

- 4 khóa dòng, 3 chứng từ: D001 có hai dòng, D002 và D003 mỗi chứng từ một dòng.
- NET = `100 + 200 - 20 + 0 = 280 USD`.
- COST = `60 + 140 - 12 + 0 = 188 USD`.
- MARGIN = `92 USD`; tỷ lệ biên = `92 / 280 × 100 = 32,857143%` khi làm tròn sáu chữ số thập phân.
- Phần dương NET = 300, phần âm = -20, trị tuyệt đối = 320 USD. Không loại số âm hoặc số 0 để làm báo cáo “gọn hơn”.

Các số đếm ở đây là **dòng đóng góp theo fixture**, không nhất thiết là số dòng của bảng kết quả BW. Nếu đầu ra đã nhóm theo COMPANY thì có một dòng A100; không được so một dòng nhóm với bốn dòng chứng từ rồi kết luận mất ba dòng. Một kiểm tra theo khóa cần đầu ra kiểm soát chi tiết đã được cấp sẵn hoặc bằng chứng tương đương được chủ dữ liệu cho phép.

## 4. Oracle độc lập: chuẩn hóa đầu vào rồi tính kỳ vọng

Khối JavaScript sau tự chứa và chỉ dùng hằng số. Nó minh họa hợp đồng của case, **không mô phỏng đầy đủ bộ xử lý biến SAP**, không gửi MDX, SQL, OData hay yêu cầu mạng. Có thể chạy trong một môi trường JavaScript thử nghiệm được phép. Các lỗi đầu vào cố ý trả về lỗi rõ ràng, không tự thay bằng dữ liệu rộng hơn. Hàm `selected(changes)` ghép các thay đổi của mỗi ca với `baseSelection`: công ty A100, năm 2026 và USD đã được bộ kiểm thử điền sẵn theo ca cơ sở. Đây không phải default của ba biến bắt buộc tại nguồn. Chỉ việc bỏ đầu vào kỳ mới kích hoạt default kỳ 011 đã quy định trong mô phỏng.

```javascript
const raw = [
  ["L01","A100",2026,"011","2026-11-01","D001","10","C01","An Phú",100,60,"USD","POSTED"],
  ["L02","A100",2026,"011","2026-11-30","D001","20","C02","Bình Minh",200,140,"USD","POSTED"],
  ["L03","A100",2026,"011","2026-11-15","D002","10","C01","An Phú",-20,-12,"USD","POSTED"],
  ["L04","A100",2026,"011","2026-11-20","D003","10",null,"Chưa gán",0,0,"USD","POSTED"],
  ["L05","A100",2026,"012","2026-12-01","D004","10","C03","An Phú",500,300,"USD","POSTED"],
  ["L06","A100",2026,"012","2026-12-31","D005","10","C02","Bình Minh",100,90,"USD","POSTED"],
  ["L07","B200",2026,"011","2026-11-01","D006","10","C01","An Phú B",300,180,"USD","POSTED"],
  ["L08","B200",2026,"011","2026-11-30","D007","10","C04","Đại An",100,80,"USD","POSTED"],
  ["L09","B200",2026,"012","2026-12-31","D008","10","C04","Đại An",-50,-40,"USD","POSTED"],
  ["L10","C300",2026,"011","2026-11-15","D009","10","C05","Nam Sơn",900,450,"USD","POSTED"],
  ["L11","A100",2025,"011","2025-11-30","D010","10","C01","An Phú",700,400,"USD","POSTED"],
  ["L12","A100",2026,"011","2026-11-25","D011","10","C02","Bình Minh",50,30,"EUR","POSTED"],
  ["L13","A100",2026,"011","2026-11-28","D012","10","C01","An Phú",40,25,"USD","DRAFT"],
  ["L14","A100",2026,"010","2026-10-31","D013","10","C01","An Phú",60,36,"USD","POSTED"],
  ["L15","A100",2026,"013","2026-12-31","D014","10","C01","An Phú",80,50,"USD","POSTED"]
];
const rows = raw.map(([id,company,year,period,date,doc,item,customer,text,net,cost,currency,status]) =>
  ({id,company,year,period,date,doc,item,customer,text,net,cost,currency,status}));
const docKey = r => ["SYN","100",r.company,r.year,r.doc].join("|");
const lineKey = r => [docKey(r),r.item].join("|");
const customerKey = r => r.company + ":" + (r.customer === null ? "#" : r.customer);
function nonEmptyList(x, name) {
  if (!Array.isArray(x) || x.length === 0 || x.some(v => typeof v !== "string" || v === "")) {
    throw new Error("INVALID_" + name);
  }
  return [...new Set(x)];
}
const baseSelection = Object.freeze({companies:["A100"],year:2026,currency:"USD"});
function selected(changes = {}) {
  const input = {...baseSelection,...changes};
  const companies = nonEmptyList(input.companies, "COMPANY");
  if (companies.some(c => !["A100","B200"].includes(c))) throw new Error("NOT_AUTHORIZED_CASE");
  const year = input.year;
  if (!Number.isInteger(year)) throw new Error("INVALID_YEAR");
  const periods = nonEmptyList(input.periods === undefined ? ["011"] : input.periods, "PERIOD");
  if (periods.some(p => !/^\d{3}$/.test(p) || +p < 1 || +p > 16)) throw new Error("INVALID_PERIOD");
  const currency = input.currency;
  if (typeof currency !== "string" || !/^[A-Z]{3}$/.test(currency)) throw new Error("INVALID_CURRENCY");
  const customers = input.customers === undefined ? null : nonEmptyList(input.customers, "CUSTOMER");
  const snapshot = input.snapshot === undefined ? "S1" : input.snapshot;
  if (!["S1","S2"].includes(snapshot)) throw new Error("INVALID_SNAPSHOT");
  const image = rows.map(r => snapshot === "S2" && r.id === "L02" ? {...r,net:220,cost:154} : {...r});
  return image.filter(r => companies.includes(r.company) && r.year === year &&
    periods.includes(r.period) && r.currency === currency && r.status === "POSTED" &&
    (customers === null || customers.includes(customerKey(r))));
}
function controls(xs) {
  if (new Set(xs.map(lineKey)).size !== xs.length) throw new Error("DUPLICATE_LINE_KEY");
  if (new Set(xs.map(r => r.currency)).size > 1) throw new Error("MIXED_CURRENCY");
  const sum = f => xs.reduce((s,r) => s + f(r), 0);
  const net = xs.length ? sum(r => r.net) : null;
  const cost = xs.length ? sum(r => r.cost) : null;
  return {
    ids: xs.map(r => r.id).sort(), rows: xs.length,
    documents: new Set(xs.map(docKey)).size,
    state: xs.length ? "HAS_ROWS" : "NO_ROWS", net, cost,
    margin: xs.length ? net - cost : null,
    marginPct: net === null || net === 0 ? null : 100 * (net - cost) / net,
    positive: xs.length ? sum(r => Math.max(r.net,0)) : null,
    negative: xs.length ? sum(r => Math.min(r.net,0)) : null,
    absolute: xs.length ? sum(r => Math.abs(r.net)) : null
  };
}
function interval(low, high) {
  if (!/^\d{3}$/.test(low) || !/^\d{3}$/.test(high) || +low < 1 || +high > 16 || low > high) {
    throw new Error("INVALID_INTERVAL");
  }
  return Array.from({length:+high - +low + 1}, (_,i) => String(+low + i).padStart(3,"0"));
}
const cases = {
  T01: {periods:["011"]},
  T02: {companies:["A100","B200"]},
  T03: {periods:["012"]},
  T04: {periods:["011","012"]},
  T05: {periods:["011","013"]},
  T06: {periods:interval("011","013")},
  T07: {customers:["A100:C01"]},
  T09: {customers:["A100:#"]},
  T11: {periods:["014"]},
  T15: {snapshot:"S2"},
  T16: {companies:["A100"],year:2026,currency:"USD"}
};
for (const [id,input] of Object.entries(cases)) console.log(id, controls(selected(input)));
const twoPeriods = selected({periods:["011","012"]});
console.log("T08", controls(twoPeriods.filter(r => r.text === "An Phú")));
console.log("T10", controls(selected().filter(r => customerKey(r) !== "A100:C01")));
const decemberByDate = rows.filter(r => r.company === "A100" && r.year === 2026 &&
  r.date >= "2026-12-01" && r.date < "2027-01-01" && r.currency === "USD" && r.status === "POSTED");
console.log("T12", controls(decemberByDate));
console.log("T13", controls(rows.filter(r => r.company === "A100" && r.period === "011" &&
  r.currency === "USD" && r.status === "POSTED")));
console.log("T14", controls(rows.filter(r => r.company === "A100" && r.year === 2026 &&
  r.period === "011" && r.currency === "USD")));
for (const [id,input] of [["T17",{periods:null}],["T18",{companies:["C300"]}]]) {
  try { console.log(id, controls(selected(input))); }
  catch (e) { console.log(id, "REJECTED", e.message); }
}
```

Các bộ lọc dùng riêng trong T08, T10, T12–T14 là **biến thể phân tích độc lập** để tính tác động, không phải chỉ dẫn thay bộ lọc nguồn bằng JavaScript. Oracle không tự chứng minh rằng một connector đã truyền đúng: nó chỉ cung cấp kết quả kỳ vọng để so với bằng chứng runtime được phép.

## 5. Ma trận ca kiểm tra: đổi đúng một yếu tố

### 5.1. Ca cơ sở, đa trị, khoảng và thành viên chưa gán

Trừ nơi ghi rõ, mọi ca dùng U_AB, S1, A100, năm 2026, USD, POSTED và không hạn chế khách hàng. Không thực hiện T02 xong rồi tiếp tục sửa thành T03 mà quên trả công ty về A100. Mỗi ca bắt đầu từ hợp đồng cơ sở mới.

| Ca | Thay đổi độc lập so với cơ sở | Tập dòng kỳ vọng | Dòng / chứng từ | NET / COST, USD | Điều cần chứng minh |
|---|---|---|---|---|---|
| T01 | Kỳ 011 tường minh | L01–L04 | 4 / 3 | 280 / 188 | Đường cơ sở đầy đủ, gồm dòng âm và 0 |
| T02 | Công ty A100 và B200, kỳ 011 | L01–L04, L07–L08 | 6 / 5 | 680 / 448 | Cả hai giá trị đơn đều tới nguồn; không chỉ giá trị đầu |
| T03 | Chỉ kỳ 012 | L05–L06 | 2 / 2 | 600 / 390 | Không giữ dữ liệu kỳ 011 từ lần trước |
| T04 | Danh sách hai kỳ 011 và 012 | L01–L06 | 6 / 5 | 880 / 578 | Hai giá trị là hợp, không phải điều kiện AND trên một ô |
| T05 | Danh sách 011 và 013 | L01–L04, L15 | 5 / 4 | 360 / 238 | Không tự thêm kỳ nằm giữa |
| T06 | Khoảng đóng 011–013 | L01–L06, L15 | 7 / 6 | 960 / 628 | Có cả kỳ 012 và giữ đúng năm tài chính |
| T07 | Khách hàng A100/C01, kỳ 011 | L01, L03 | 2 / 2 | 80 / 48 | Chọn theo khóa đúng, không dựa mô tả |
| T08 | Hai kỳ 011/012, lọc nhãn An Phú thay khóa | L01, L03, L05 | 3 / 3 | 580 / 348 | Đây là biến thể sai nếu yêu cầu thực là A100/C01 |
| T09 | Chỉ thành viên chưa gán A100/# | L04 | 1 / 1 | 0 / 0 | Một dòng 0 hợp lệ khác tập rỗng |
| T10 | Loại A100/C01 khỏi ca T01 | L02, L04 | 2 / 2 | 200 / 140 | Phép loại không được trở thành phép chỉ chọn C01 |
| T11 | Chỉ kỳ 014 hợp lệ nhưng không có phát sinh | Không có dòng | 0 / 0 | NULL / NULL | Ghi NO_ROWS, không giả tạo một giao dịch 0 |

T08 và T10 trong oracle là phép lọc trên hằng số, dùng để hiểu khác biệt về tập dòng. Chỉ đánh dấu connector hỗ trợ loại trừ khi kiểu biến, biểu diễn request và phiên bản tài liệu cho chính đường kết nối đều cho phép. Nếu không hỗ trợ, kết quả test phải là “không hỗ trợ lựa chọn đó”, không phải âm thầm chuyển nghĩa.

### 5.2. Ca ngày, năm, trạng thái và ảnh chụp

| Ca | Biến thể độc lập | Dòng / chứng từ | NET / COST, USD | Cách diễn giải đúng |
|---|---|---|---|---|
| T12 | Thay kỳ 012 bằng ngày 01/12 đến trước 01/01 năm sau | 3 / 3 | 680 / 440 | L15 kỳ 013 cũng vào; không tương đương T03 |
| T13 | Bỏ điều kiện năm khỏi cơ sở | 5 / 4 | 980 / 588 | L11 năm 2025 thêm 700/400; không phải tăng trưởng kỳ 011 năm 2026 |
| T14 | Bỏ hạn chế POSTED khỏi cơ sở | 5 / 4 | 320 / 213 | L13 DRAFT thêm 40/25; không phải lỗi tổng hợp tiền |
| T15 | Chạy đúng đầu vào cơ sở trên S2 | 4 / 3 | 300 / 202 | L02 đổi 20/14; khác snapshot không chứng minh sai mapping |
| T16 | Không truyền đầu vào kỳ | 4 / 3 | 280 / 188 | Chỉ đúng vì default 011 đã được định nghĩa trong fixture |
| T17 | Truyền kỳ `null` | Không có output dữ liệu hợp lệ | Không áp dụng | Từ chối theo hợp đồng test; không đổi thành đọc mọi kỳ |
| T18 | Yêu cầu công ty C300 | Không có output dữ liệu hợp lệ | Không áp dụng | Từ chối theo chính sách mô phỏng U_AB; không thay tài khoản để tiếp tục |

T12–T14 là mô phỏng các cấu hình sai, không đề nghị xóa hạn chế trên query đang vận hành. Người học chỉ tính chúng trên hằng số. Nếu cần thử tình huống sai trong sản phẩm, chủ sandbox phải cung cấp đối tượng và tài khoản kiểm thử đúng phạm vi.

### 5.3. Không dùng một dấu phân cách như hợp đồng đa trị

Nhập `A100,B200` có thể là hai member, một chuỗi không hợp lệ hoặc một trường hợp cần cú pháp riêng. Tài liệu Navigator của Power Query BW minh họa biểu diễn đa trị bằng member ID trong ngữ cảnh của connector đó; không suy thành quy tắc chung cho mọi add-in hoặc endpoint.

Khi kiểm đa trị, lưu bản chuẩn hóa có hai phần tử riêng và kết quả theo từng phần tử. Một tổng 680 có thể do chọn đủ A100/B200, nhưng cũng có thể do chọn sai một dòng khác tạo cùng tổng. T02 cần đủ bốn khóa A100 và hai khóa B200, hoặc bằng chứng kiểm soát tương đương đã được phép; không chỉ cần số 680.

## 6. Cùng NET 280 nhưng khác ý nghĩa: biến nguồn và lọc sau tải

### 6.1. Hợp đồng của measure tỷ trọng

Case có thêm `SHARE_OF_SELECTED_NET`: NET của một công ty chia tổng NET của **tập công ty được chọn tại nguồn**, cùng năm, kỳ, currency và trạng thái. Measure này do mô hình học tập định nghĩa, không phải tên key figure SAP chuẩn và không khẳng định mọi công thức tỷ trọng BW đều dùng cùng mẫu số.

Với U_AB, năm 2026, kỳ 011, USD:

| Cách tạo tập tại nguồn | Công ty được trả | NET | Mẫu số tại nguồn | SHARE_OF_SELECTED_NET |
|---|---|---:|---:|---:|
| Biến công ty chỉ A100 | A100 | 280 | 280 | 100% |
| Biến công ty A100 và B200 | A100 | 280 | 680 | 41,176471% |
| Biến công ty A100 và B200 | B200 | 400 | 680 | 58,823529% |

Nếu tải hai dòng công ty của lần chạy rộng rồi **chỉ ẩn dòng B200**, số NET nhìn thấy vẫn là 280 nhưng tỷ trọng đã tính tại nguồn của A100 vẫn là 41,176471%. Không được tự đổi nhãn thành “100% doanh thu được chọn” nếu chữ “được chọn” trong hợp đồng đang chỉ biến nguồn.

Một measure DAX tính lại trên mô hình cục bộ có thể cho kết quả khác tùy định nghĩa và ngữ cảnh lọc. Điều đó không làm ví dụ sai; nó cho thấy phải ghi rõ measure nào do nguồn tính, measure nào do công cụ ngoài tính và mẫu số mỗi bên là gì. Không lấy tên cột giống nhau làm bằng chứng tương đương.

### 6.2. Ví dụ M hoàn toàn cục bộ

Đoạn M dưới đây chỉ dựng hai bảng bằng hằng số, không dùng connector. Nó tái hiện việc giữ nguyên tỷ trọng đã tính trước khi bỏ dòng. Có thể dùng trong một Blank Query thử nghiệm nếu được phép; không dán vào truy vấn SAP thật.

```powerquery
let
    SourceWide = #table(
        type table [Company = text, Net = number],
        {{"A100", 280}, {"B200", 400}}
    ),
    WideDenominator = List.Sum(SourceWide[Net]),
    ShareBeforeLocalFilter = Table.AddColumn(
        SourceWide,
        "SourceShare",
        each [Net] / WideDenominator,
        type number
    ),
    OnlyAAfterCalculation = Table.SelectRows(
        ShareBeforeLocalFilter,
        each [Company] = "A100"
    ),
    SourceNarrow = #table(
        type table [Company = text, Net = number],
        {{"A100", 280}}
    ),
    NarrowDenominator = List.Sum(SourceNarrow[Net]),
    NarrowShare = Table.AddColumn(
        SourceNarrow,
        "SourceShare",
        each [Net] / NarrowDenominator,
        type number
    )
in
    [FilteredAfterCalculation = OnlyAAfterCalculation, SelectedBeforeCalculation = NarrowShare]
```

Output là một record chứa hai bảng. Cả hai có A100 và NET 280. Bảng `FilteredAfterCalculation` có tỷ lệ `280/680`; bảng `SelectedBeforeCalculation` có tỷ lệ `280/280`. Đây là kết quả kỳ vọng theo phép tính, không phải xác nhận đã chạy engine M trong bài này.

### 6.3. Khi nào có thể tương đương?

Với một measure cộng được, cùng tập dòng đầu vào, không có tính toán phụ thuộc phạm vi chọn, không có cắt ngọn dữ liệu và cùng danh tính, lọc chính xác những dòng đó trước hoặc sau tải **có thể** bảo toàn tổng. Nhưng kết luận này cần hợp đồng cụ thể, không được dùng ngược để suy rằng lọc đã diễn ra tại nguồn.

Có hai mục tiêu nghiệm thu khác nhau:

- **Đúng đầu ra:** tập và số cuối đáp ứng câu hỏi nghiệp vụ.
- **Đúng đường thực thi:** biến hoặc phép lọc được xử lý đúng tầng theo thiết kế, trong phạm vi được phép.

Một ca đúng đầu ra có thể chưa đủ bằng chứng cho mục tiêu thứ hai. Ngược lại, một biến đã tới nguồn đúng vẫn có thể đi với measure sai do công cụ ngoài cộng lại tỷ lệ. Phải chấm hai điều kiện riêng trong hồ sơ.

## 7. Kiểm tra trên từng công cụ mà không nhầm đường chạy

### 7.1. Power Query BW ở đường Import

Trên bản kết nối thử đã được cấp sẵn, trước hết xác nhận đang chọn đúng BW query bằng tên kỹ thuật, không chọn InfoProvider khác chỉ vì cùng nhãn. Ghi chế độ Import, phiên bản connector và đối tượng, rồi nhập ca T01 qua tham số query được hỗ trợ. Chỉ làm mới dữ liệu thử trong phạm vi đã được phê duyệt.

Trong Applied Steps, kiểm tra nơi các tham số được áp và nơi thêm bộ lọc. Nếu đọc M do công cụ sinh, `Cube.ApplyParameter` là hàm áp tham số cho cube; chữ ký tổng quát là `Cube.ApplyParameter(cube, parameter, arguments)`. Nó không tự quy định member ID hay cấu trúc đối số cho mọi nguồn. Tra [Cube.ApplyParameter](https://learn.microsoft.com/en-us/powerquery-m/cube-applyparameter) và dùng metadata của đúng query; không lấy một đoạn mã mẫu trên mạng để đoán tên kỹ thuật.

Tài liệu BW của Microsoft mô tả dấu hiệu cube/table để xem một phép lọc đang còn thuộc truy vấn cube hay đã là phép lọc trên bảng. Đây là bằng chứng hữu ích cho đúng giao diện được tài liệu mô tả, không phải bằng chứng duy nhất áp dụng cho mọi host. Nếu giao diện phiên bản đang dùng không hiển thị dấu hiệu đó, ghi rõ và dùng bằng chứng khác được hỗ trợ.

Tài liệu [query folding](https://learn.microsoft.com/en-us/power-query/query-folding-basics) giải thích rằng phép biến đổi được hỗ trợ có thể được thực hiện ở nguồn, còn phần không đẩy được sẽ chạy trong engine Power Query. Vì vậy, không nhìn riêng tên `Table.SelectRows` rồi kết luận chắc chắn local; phải xét trạng thái thực thi của bước và connector. Không chỉnh mã để cố ép folding khi chưa chứng minh tương đương nghiệp vụ.

Sau refresh, so mã ca và tập đầu vào có hiệu lực với output. Một preview có thể chỉ giúp đọc mẫu; biên bản không được ghi tổng toàn bộ từ vài dòng preview. Với nguồn đa chiều, chọn chiều khác có thể làm thay grain kết quả, nên giữ cùng danh sách chiều/measure giữa hai lần đối chiếu.

### 7.2. Power BI BW DirectQuery và màn hình service

Không sao chép quy trình Applied Steps của Import sang BW DirectQuery. Microsoft mô tả đường OLAP DirectQuery và vị trí thay các tham số trong [Connect to SAP Business Warehouse by using DirectQuery](https://learn.microsoft.com/en-us/power-bi/connect-data/desktop-directquery-sap-bw). Kiểm đúng chế độ và giao diện của bản triển khai; không tìm một Power Query Editor giống Import rồi cho rằng thiếu editor là lỗi kết nối.

Tài liệu hiện hành về [Edit SAP variables in Power BI](https://learn.microsoft.com/en-us/power-bi/connect-data/service-edit-sap-variables) có các điều kiện cho việc người dùng sửa biến, gồm DirectQuery, SSO qua gateway và các giới hạn theo nguồn/host. Vì vậy, không kết luận chung “service luôn cho sửa” hoặc “đã publish thì không bao giờ sửa được”. Với HANA, tài liệu này giới hạn tính năng đó ở mô hình đa chiều, không phải nguồn relational.

Trong bài này không publish và không cấu hình gateway hoặc SSO. Nếu sản phẩm đã có đường service được quản trị phê duyệt, coi đó là một lượt nghiệm thu riêng: ghi danh tính có hiệu lực, biến mặc định, phần ghi đè của người xem, mốc thực thi và output. Không mặc định bookmark, trạng thái bộ lọc đã lưu hoặc refresh hình ảnh đã thay giá trị nguồn. Nút **Apply** hoặc **Edit variables** cần được đối chiếu với một lượt trả kết quả cụ thể.

### 7.3. SAP Analytics Cloud, add-in for Microsoft Excel

Không đồng nhất add-in này với SAP Analysis for Microsoft Office hoặc Power Query trong Excel. SAP Learning mô tả prompt ở phạm vi workbook và phạm vi table; ID và mô tả có thể được hiển thị khác nhau. Xem [Working with Variables and Prompts](https://learning.sap.com/courses/creating-workbooks-using-the-sap-analytics-cloud-add-in-for-microsoft-excel/working-with-variables-and-prompts-in-the-sap-analytics-cloud-add-in-for-microsoft-excel_a4486385-f089-4d5c-b4b8-9aa5ae10440e).

Một workbook có hai bảng cần kiểm mapping của cả hai. Bảng A đổi sang kỳ 012 không chứng minh bảng B cũng đổi, nhất là khi prompt áp cho table đang được chọn. Trong case học tập, đặt tên hai bảng `Revenue_Main` và `Revenue_Check`, ghi nguồn của mỗi bảng, rồi đối chiếu kỳ có hiệu lực và các khóa. Không sửa một ô tiêu đề “Tháng 12” để thay cho việc đổi biến.

### 7.4. Datasphere, HANA và giao diện khác

Nếu nguồn thực là HANA calculation view hoặc Datasphere analytic model, trước khi dùng ma trận cần bổ sung hợp đồng thực của tham số và giao diện đã được hỗ trợ. Bài này không biến tên `V_PERIOD` thành tên thật của một parameter HANA, không đổi BW member syntax thành OData filter syntax và không bảo đảm mọi loại range đều có ở mọi giao diện.

Câu hỏi đối chiếu vẫn giữ nguyên: giá trị nào tới logic nào, trước hoặc sau bước tính nào, bằng danh tính nào, trên mốc dữ liệu nào? Nếu nguồn không phơi bày một biến cần thiết qua giao diện được chọn, báo giới hạn cho chủ sản phẩm dữ liệu. Không lấy đường SQL trực tiếp tới bảng bên dưới để né ngữ nghĩa hoặc quyền của mô hình.

## 8. Sản phẩm mẫu: hồ sơ kiểm chứng hoàn chỉnh cho ca công ty

### 8.1. Thiết kế bài thử

Nhóm cần chứng minh báo cáo doanh thu USD kỳ 011 năm 2026 có thể chọn A100 ở **biến nguồn**, không chỉ lọc ẩn B200. Sản phẩm mẫu gồm fixture, oracle, hai output tổng hợp và hồ sơ sau. Các giá trị trong hồ sơ đều là kết quả kỳ vọng giả lập.

| Thành phần | Giá trị đã chốt trong case |
|---|---|
| Nguồn | Q_SYN_FILTER_DIAG v1, ảnh dữ liệu S1 |
| Người thử | U_AB, được phê duyệt A100/B200, không kiểm C300 trên hệ thống thật |
| Lượt WIDE | V_COMPANY = A100 và B200; năm 2026; kỳ 011; USD; POSTED |
| Lượt NARROW | Chỉ đổi V_COMPANY thành A100, các yếu tố khác giữ nguyên |
| Bằng chứng đầu vào | Bản chuẩn hóa tách thành viên, ID biến và nguồn, mã ca/lượt chạy |
| Bằng chứng xử lý | Giá trị có hiệu lực tại nguồn do đầu mối được phép cung cấp, hoặc bằng chứng được hỗ trợ tương đương |
| Kiểm soát WIDE | 6 khóa đóng góp, 5 chứng từ; 680/448 USD; hai nhóm công ty |
| Kiểm soát NARROW | 4 khóa đóng góp, 3 chứng từ; 280/188 USD; chỉ nhóm A100 |
| Kiểm measure phụ thuộc lựa chọn | SHARE A100 ở WIDE = 280/680; ở NARROW = 280/280 |
| Giới hạn | Chưa chạy SAP/connector thật; chưa nghiệm thu service, gateway hay bản xuất |

**Đầu ra tổng hợp hoàn chỉnh kỳ vọng:** Mỗi hàng dưới đây có cùng năm 2026, kỳ 011, USD, POSTED và S1. Số dòng/chứng từ là số đóng góp trước tổng hợp; bảng công ty là grain đầu ra. Không cộng chồng các lượt WIDE và NARROW.

| Lượt | COMPANY | Khóa đóng góp | Dòng / chứng từ | NET / COST, USD | Mẫu số SHARE, USD | SHARE_OF_SELECTED_NET |
|---|---|---|---|---|---:|---:|
| WIDE | A100 | L01–L04 | 4 / 3 | 280 / 188 | 680 | 41,176471% |
| WIDE | B200 | L07–L08 | 2 / 2 | 400 / 260 | 680 | 58,823529% |
| NARROW | A100 | L01–L04 | 4 / 3 | 280 / 188 | 280 | 100% |

Bảng này, các tập khóa ở mục 5, oracle ở mục 4 và hồ sơ JSON ở mục 8.3 tạo thành sản phẩm có thể đối chiếu lại. Các tỷ lệ được làm tròn để trình bày; khi kiểm, dùng phân số gốc hoặc quy tắc precision đã thống nhất. Chưa có observed từ SAP/connector thật, nên các hàng trên không phải trạng thái runtime PASS.

Ba quyết định làm test có thể phân biệt nguyên nhân:

1. **Giữ cố định snapshot, danh tính và các đầu vào còn lại.** Nếu đồng thời đổi sang S2, NET A100 thành 300; không còn tách được ảnh hưởng của biến công ty khỏi thay đổi dữ liệu.
2. **Đo cả khóa và một measure phụ thuộc tập chọn.** NET 280 có thể đạt sau khi chỉ ẩn B200. SHARE giúp phân biệt hai cách tính của case, còn tập khóa chặn kết luận nhầm khi có dòng thay thế bù số tiền.
3. **Ghi đầu ra trước và sau bộ lọc công cụ ngoài.** Nếu NARROW thực chất vẫn nhận hai nhóm rồi ẩn một, output cuối không đủ chỉ ra vị trí xử lý. Giữ bằng chứng tối thiểu tại đúng ranh giới giúp phát hiện sự khác biệt mà không thu dữ liệu ngoài phạm vi.

### 8.2. Điều kiện chấp nhận

| Đầu vào đã chốt (Given) | Phép kiểm (When) | Đầu ra bắt buộc và quyết định (Then) |
|---|---|---|
| WIDE có A100/B200, cùng U_AB/S1 và các biến còn lại | Xác nhận hai giá trị có hiệu lực rồi so hai nhóm và khóa đóng góp | Đúng 6 dòng/5 chứng từ, NET/COST 680/448 USD; SHARE hai công ty như bảng trên. Không gộp currency, bỏ dòng 0 hay chỉ kiểm giá trị đầu |
| NARROW chỉ đổi biến công ty thành A100 | Nối bằng chứng giá trị nguồn với đúng lượt và đối chiếu tập khóa, tiền, tỷ trọng | Đúng L01–L04, 4 dòng/3 chứng từ, 280/188 USD và SHARE 100%; không chỉ đổi caption. Chỉ ghi runtime đạt khi có observed tương ứng |
| Màn hình cuối A100/280 nhưng chưa có bằng chứng nguồn hoặc tỷ trọng | Đánh giá riêng cổng đúng số và cổng truyền biến | Ghi **đạt một phần đối chiếu số, chưa đủ bằng chứng truyền biến**; không suy nguyên nhân từ tổng hoặc tuyên bố cả đường chạy đã đạt |
| Nguồn vẫn trả WIDE, bước local giữ A100 | So measure trước và sau lọc theo đúng định nghĩa nguồn | NET vẫn 280 nhưng SHARE nguồn là 280/680; không ghi biến nguồn A100 đạt. Nếu chọn thiết kế khác, đánh giá lại measure, lượng dữ liệu và quyền trước khi chấp nhận |

**Nhánh ngoại lệ:** Nếu người thử không được phép đọc tập khóa, không tự xin truy cập rộng hơn hay thay tài khoản. Dùng số kiểm soát đã phê duyệt ở đúng grain và ghi mức bảo đảm bị giới hạn. Nếu công cụ không hỗ trợ loại biến, trả kết quả “không hỗ trợ” cho đường đó. Nếu chỉ có dữ liệu S2, tính lại kỳ vọng S2 và mở một ca mới; không sửa kỳ vọng S1 âm thầm sau khi nhìn kết quả.

### 8.3. Tên và giá trị không đủ nếu thiếu dấu vết lượt chạy

Có thể dùng hồ sơ chuẩn hóa sau trong biên bản. Đây là **mẫu dữ liệu mô tả**, không phải payload API và không chứa endpoint hoặc thông tin xác thực:

```json
{
  "case": "VAR-COMP-NARROW",
  "source": "Q_SYN_FILTER_DIAG",
  "modelVersion": "v1",
  "snapshot": "S1",
  "identityScope": "U_AB: A100,B200",
  "effectiveSelection": {
    "company": ["A100"],
    "fiscalYear": 2026,
    "fiscalPeriod": ["011"],
    "currency": "USD",
    "status": "POSTED"
  },
  "expectedControl": {"lines": 4, "documents": 3, "net": 280, "cost": 188},
  "expectedCompanyRows": 1,
  "expectedShareA100": 1,
  "runtimeEvidence": "NOT_EXECUTED_IN_THIS_LESSON"
}
```

Trong triển khai, bổ sung mã lượt thực thi hoặc tham chiếu bằng chứng được phép, thời điểm và trạng thái thực tế. Không lưu mật khẩu, token, session cookie hoặc file chứa credentials trong hồ sơ. Kết quả có dữ liệu thật phải theo phạm vi lưu trữ/chia sẻ đã được chủ dữ liệu chấp thuận; một bằng chứng tối thiểu không cần là bản dump toàn bộ báo cáo.

## 9. Chẩn đoán khi đầu ra không giống kỳ vọng

### 9.1. Đi từ ngữ cảnh tới phép tính

Thứ tự có ích là kiểm đúng query/version và đường chạy; xác nhận lượt làm mới; kiểm snapshot và danh tính; đọc biến có hiệu lực; đối chiếu tập khóa; cuối cùng mới so công thức và định dạng. Đây là thứ tự điều tra, không khẳng định nguyên nhân trước khi có bằng chứng.

| Dấu hiệu | Giả thuyết cần kiểm | Dữ kiện phân biệt | Cách xử lý trong phạm vi bài |
|---|---|---|---|
| Chọn 012 nhưng vẫn thấy 280 | Chưa Apply, dữ liệu cũ hoặc mapping giữ 011 | Mốc refresh, giá trị có hiệu lực, có L05/L06 hay L01–L04 | Ghi ngoại lệ; chạy lại ca trên bản thử được phép sau khi xác nhận cấu hình |
| Chọn A100/B200 nhưng chỉ có A100 | Chỉ giá trị đầu được ánh xạ, quyền khác, hoặc bộ lọc nền còn A100 | Danh sách chuẩn hóa, phạm vi quyền, output trước lọc ngoài | Không tự cấp rộng quyền; tách lỗi đầu vào với giới hạn truy cập |
| NET A100 = 280 nhưng SHARE = 41,176471% | Đang giữ measure tính từ tập WIDE | Mẫu số nguồn là 680; có hoặc đã từng có nhóm B200 trong cùng output | So NARROW thực sự, không sửa nhãn tỷ trọng |
| Tổng 600 được kỳ vọng nhưng nhận 680 | Đã thay kỳ 012 bằng tháng 12 | L15 kỳ 013 có trong tập; ngày vẫn 31/12 | Giữ biến kỳ đúng nghĩa và tách ca lọc ngày |
| Tổng 280 thành 980 | Mất điều kiện năm tài chính | Có L11 năm 2025 | Dùng cặp năm/kỳ đúng; không suy năm từ caption |
| NET 280 thành 320 | DRAFT lọt vào hoặc cấu hình trạng thái khác | Có L13; COST thành 213 | Xác minh hạn chế trạng thái thay vì đổ lỗi SUM |
| Số tiền 0 nhưng không biết có dữ liệu | L04 hợp lệ hoặc tập rỗng bị đổi thành 0 | T09 có 1 khóa; T11 không có khóa, SUM không có giá trị | Giữ trạng thái HAS_ROWS/NO_ROWS riêng |
| Chọn An Phú ra 580 thay vì 80 | Dùng mô tả chung cho hai khách hàng | Có L05 của C03 bên cạnh C01 | Chọn đúng khóa, không tự sửa mô tả nguồn |
| Đầu vào giống nhau, NET = 300 | Có thể đang ở S2 | L02 = 220/154, các khóa không đổi | Chốt lại mốc dữ liệu, không kết luận biến lỗi từ một số tổng |
| Bảng đối soát đúng nhưng biểu đồ sai | Biểu đồ còn bộ lọc, measure hoặc cache khác | So field/measure, nguồn, thời điểm, phạm vi table | Không dùng một bảng đúng để nghiệm thu toàn workbook |

## Lỗi thường gặp và cách sửa

| Cách làm sai / biểu hiện | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Ghi mỗi mô tả biến, bỏ tên kỹ thuật | Hai nguồn cùng caption dễ bị ánh xạ nhầm; lựa chọn nhìn đúng nhưng đến sai biến | Ghi query/version và ID biến; đối chiếu metadata, giá trị truyền và có hiệu lực cho cùng lượt |
| Coi không nhập, null, chuỗi rỗng, danh sách rỗng và member chưa gán là một | Trộn các trạng thái đầu vào có thể đọc sai phạm vi hoặc che lỗi; T09 có dòng 0 còn T11 không có dòng | Chốt hợp đồng từng trạng thái; thử T09/T11/T16/T17 riêng, chọn initial member theo metadata, không gõ null thay mã |
| Đổi danh sách hai kỳ thành khoảng | Khoảng tự thêm các kỳ ở giữa; T06 nhiều hơn T05 đúng L05/L06 và 600/390 USD | Lưu các phần tử hoặc hai cận đã chuẩn hóa; dùng đúng loại biến/connector hỗ trợ, không đổi ngầm ý nghĩa |
| Lấy số dòng nhóm làm số dòng chứng từ | Một nhóm A100 có thể chứa 4 dòng/3 chứng từ; bộ đếm sai grain dẫn tới kết luận mất dữ liệu | Ghi grain của từng output và bộ đếm; dùng khóa đầy đủ hoặc số kiểm soát đóng góp được phê duyệt |
| So hai tài khoản hoặc hai snapshot rồi quy lỗi truyền filter | Phạm vi quyền hoặc dữ liệu đã đổi; S2 cho 300/202 dù vẫn bốn khóa cơ sở | Cố định danh tính, S1 và các đầu vào còn lại; tách ca S2, không mở rộng quyền hay sửa kỳ vọng S1 sau quan sát |
| Dùng tốc độ nhanh/chậm để kết luận folding | Cache, chiều chọn và tải hệ thống cũng đổi thời gian; tốc độ không chỉ ra vị trí xử lý | Dùng dấu hiệu cube/table đúng giao diện tài liệu và bằng chứng thực thi được phép; không suy chỉ từ tên bước hoặc thời gian |
| Nới dung sai tiền hoặc bỏ số âm để khớp | Lỗi phạm vi bị che thay vì được giải thích; tổng không còn theo tập chứng từ đã chốt | Giữ L03 âm, L04 bằng 0 và điều kiện năm/kỳ/trạng thái; so khóa và các tổng có dấu trước khi xét định dạng |
| Đọc rộng rồi chỉ ẩn dữ liệu và coi filter là quyền | Dữ liệu có thể đã được chuyển tới tầng tiêu thụ; ẩn dòng không chứng minh giới hạn truy cập | Giữ nguyên quyền được cấp và kiểm effective identity; chỉ đọc đúng thiết kế, báo ngoại lệ cho chủ dữ liệu, không tự tạo hay đổi cơ chế quyền |
| Dùng một ca Desktop để nghiệm thu service, gateway, add-in và bản xuất | Mỗi đường có thể có giá trị đã lưu, danh tính và snapshot khác; kết luận vượt quá bằng chứng | Lập trạng thái và ca riêng cho từng đường được phê duyệt; giữ phần chưa kiểm là chưa kiểm, không tự publish |

## Bài thực hành

Mọi bài dùng fixture độc lập, không cộng dồn thay đổi. Khi giải, ghi cả tập dòng và ý nghĩa, không chỉ tính một số tổng. Phần đáp án ở sau để người học tự làm trước.

### Bài 1. Nút chọn công ty đã đổi, biến nguồn đã đổi chưa?

Một bảng nhận hai nhóm A100/B200 của WIDE. Sau khi người dùng chọn A100, màn hình còn một dòng, NET 280, COST 188, SHARE 41,176471%. Người dùng nói “biến công ty A100 chạy đúng vì tổng khớp”. Bạn có thể kết luận gì? Nêu ít nhất ba bằng chứng cần kiểm trước khi xác nhận đúng đường thực thi.

### Bài 2. Hai giá trị hoặc một khoảng

Người dùng yêu cầu hai kỳ 011 và 013. Cấu hình cuối lại truyền một khoảng 011–013. Tính chênh lệch về số dòng, chứng từ, NET và COST. Những khóa nào chứng minh lỗi? Nếu tổng cuối vẫn được định dạng cùng USD thì điều đó có làm lỗi nhẹ hơn không?

### Bài 3. Thành viên chưa gán và không có phát sinh

So T09 với T11. Ghi số dòng, số chứng từ, NET/COST và tỷ lệ biên. Vì sao thay cả hai bằng một dòng `0, 0, 0%` làm mất bằng chứng quan trọng? Trong connector thật, có nên gõ chữ `null` để chọn member chưa gán không?

### Bài 4. Nhãn khách hàng gây lọt phạm vi

Giữ A100, USD, POSTED, năm 2026, hai kỳ 011 và 012. Yêu cầu đúng là khách hàng A100/C01 nhưng bảng lọc bằng CUSTOMER_TEXT = An Phú. Tính kết quả đúng và kết quả theo nhãn, rồi tính phần chênh NET/COST. Nêu khóa khách hàng và khóa dòng gây khác biệt.

### Bài 5. Cùng tham số nhưng khác ảnh chụp

Một bản kiểm S1 cho 280/188; báo cáo dùng cùng bốn khóa cơ sở nhưng cho 300/202. Có đủ cơ sở nói biến kỳ không truyền không? Tính lại MARGIN và tỷ lệ biên của S2, làm tròn sáu chữ số thập phân. Nêu cách tổ chức lại phép thử để tách lỗi mapping khỏi thay đổi dữ liệu.

### Bài 6. Hai bảng trên một workbook

Workbook có bảng doanh thu chính và bảng đối soát. Người thử đổi prompt của table chính từ kỳ 011 sang 012; bảng chính cho 600/390 nhưng bảng đối soát vẫn 280/188. Hãy viết kết luận ngắn không quy lỗi quá mức. Nêu tối thiểu bốn thông tin phải kiểm và điều kiện để đánh dấu cả workbook đã đạt.

### Tự đối chiếu bài thực hành

<details>
<summary>Đáp án và lập luận cho Bài 1–6</summary>

**Bài 1.** Đã biết màn hình cuối có số tiền giống ca A100, nhưng SHARE phù hợp với mẫu số 680 của WIDE, không phải mẫu số 280 của NARROW theo hợp đồng case. Chưa đủ bằng chứng A100 là biến có hiệu lực tại nguồn. Cần kiểm mapping/giá trị truyền, giá trị có hiệu lực hoặc bằng chứng xử lý được phép cho đúng lượt, output trước bộ lọc ngoài, định nghĩa measure và mốc refresh/snapshot. Có thể báo “số tiền cuối khớp, chưa nghiệm thu truyền biến”; không kết luận backend sai chỉ từ ảnh màn hình.

**Bài 2.** Yêu cầu danh sách có 5 dòng/4 chứng từ, NET/COST 360/238. Khoảng có 7 dòng/6 chứng từ, 960/628. Chênh là 2 dòng, 2 chứng từ, 600/390 USD; L05 và L06 của kỳ 012 là bằng chứng. Cùng currency chỉ giúp phép so có đơn vị hợp lệ, không biến hai tập khác nhau thành cùng yêu cầu nghiệp vụ.

**Bài 3.** T09 có L04, 1 dòng/1 chứng từ, NET/COST 0/0 và tỷ lệ biên NULL vì mẫu số 0. T11 không có dòng/chứng từ; NET/COST không có giá trị, trạng thái NO_ROWS, tỷ lệ NULL. Gộp thành một dòng 0 làm mất khác biệt giữa một giao dịch 0 đã biết và không có dữ liệu trong phạm vi. Member chưa gán phải chọn theo metadata của connector; `null` không phải cú pháp thay thế chung.

**Bài 4.** Khóa A100/C01 giữ L01/L03: NET 80, COST 48, MARGIN 32. Lọc nhãn còn thêm L05 của A100/C03: NET 580, COST 348, MARGIN 232. Phần chênh NET/COST 500/300 là đúng L05, không phải một phép đổi tiền hay làm tròn. Dùng khóa ghép được xác nhận; không khử trùng theo nhãn hoặc theo số tiền.

**Bài 5.** Không. S2 vẫn giữ 4 khóa/3 chứng từ nhưng L02 đổi từ 200/140 thành 220/154. MARGIN S2 = 300 - 202 = 98; tỷ lệ = 98/300 × 100 = 32,666667%. Chốt cùng snapshot hoặc dùng đúng kỳ vọng cho từng snapshot rồi chạy lại ca chỉ thay một biến. Ghi S1 và S2 thành hai hồ sơ, không sửa số S1 để hợp thức hóa kết quả mới.

**Bài 6.** “Hai bảng đang trả kết quả phù hợp với hai kỳ khác nhau; chưa đủ cơ sở kết luận truy vấn nguồn hoặc connector lỗi.” Kiểm nguồn/query của từng bảng, phạm vi prompt table/workbook, giá trị có hiệu lực, mốc refresh/cache, danh tính và các bộ lọc nền. Chỉ đánh dấu cả workbook khi cả hai đầu ra dùng đúng hợp đồng đã thống nhất, có bằng chứng cho từng nguồn và đối chiếu cùng ngữ cảnh; một bảng đúng không đại diện cho bảng còn lại.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao ảnh prompt và mã M chứa đúng A100 vẫn chưa chứng minh lần trả dữ liệu đang xem dùng A100 tại nguồn?
2. Một filter cột trong Power Query có luôn được xử lý local không? Ngược lại, tên biến xuất hiện trong UI có luôn bảo đảm mapping đúng không?
3. Vì sao “default của biến kỳ” và “default filter của BEx query trong công cụ SAP” cần được kiểm riêng?
4. Khi query chỉ trả một dòng A100, có được ghi rằng nguồn chỉ có một dòng chứng từ không?
5. Với case này, điều gì phân biệt yêu cầu kỳ 012 với lọc ngày trong tháng 12?
6. Nếu không được phép nhận khóa chứng từ, nên làm gì thay vì đổi sang tài khoản rộng hơn?
7. Vì sao một phép thử Desktop không tự nghiệm thu giá trị biến và phạm vi quyền trên service?

<details>
<summary>Gợi ý trả lời tự kiểm tra</summary>

1. Ảnh cho biết lựa chọn hiển thị; M cho biết một cấu hình. Có thể chưa Apply, chưa refresh, đang xem output khác, hoặc nguồn có default/mapping khác. Cần nối đúng cấu hình với đúng lượt và giá trị có hiệu lực.
2. Không cho cả hai. Một số filter có thể được đẩy về nguồn; phải xem bằng chứng thực thi của đường đó. Tên và nhãn không đủ chứng minh biến đến đúng query hoặc đúng nhánh logic.
3. Hai cơ chế khác nhau, và giao diện công khai có thể không giữ hành vi default giống công cụ SAP. Chốt đầu vào tường minh hoặc xác nhận giá trị có hiệu lực; không suy từ trạng thái mở báo cáo.
4. Không. Một dòng có thể là một nhóm tổng hợp từ bốn dòng fixture. Phải ghi grain và ngữ nghĩa bộ đếm; không dùng số dòng truyền tải thay số dòng chứng từ.
5. L15 thuộc kỳ 013 nhưng ngày 31/12, nên lọc ngày tháng 12 lấy thêm 80/50 USD. Kỳ và ngày không thay nhau khi hợp đồng nguồn không nói tương đương.
6. Dùng số kiểm soát hoặc bản trích tối thiểu đã được chủ dữ liệu phê duyệt; ghi giới hạn kết luận và phần chưa xác minh. Không tự mở rộng truy cập để lấy bằng chứng.
7. Đường service có thể dùng giá trị đã lưu, cơ chế thực thi, danh tính hoặc trạng thái khác. Cần một ca riêng trên đường đã được phê duyệt, không tự publish để hoàn tất bài này.

</details>

## Checklist nghiệm thu

Một hồ sơ đủ đọc lại cần có các thành phần sau, không cần thu thêm dữ liệu ngoài mục tiêu kiểm thử:

- [ ] Query hoặc đối tượng nguồn đã được xác nhận bằng tên kỹ thuật, phiên bản và giao diện hỗ trợ.
- [ ] Công cụ, chế độ kết nối và host thực thi đã được ghi riêng, không gộp Import với DirectQuery.
- [ ] Danh tính/phạm vi được phép và snapshot hoặc mốc dữ liệu của hai phía đối chiếu trùng hợp đồng.
- [ ] Hợp đồng từng biến ghi đủ kiểu, cardinality lựa chọn, default và cách xử lý thiếu/initial.
- [ ] Giá trị yêu cầu, giá trị truyền đã chuẩn hóa và bằng chứng giá trị có hiệu lực cùng trỏ tới đúng lượt.
- [ ] Các bộ lọc nền và biến đổi sau tải còn ảnh hưởng output đã được liệt kê và kiểm tra.
- [ ] Grain, khóa, bộ đếm và số tiền có đơn vị đã được so ở mức bằng chứng được phép; NARROW có đủ L01–L04, không bỏ dòng 0.
- [ ] Ca đơn trị, đa trị, khoảng, không dòng và đầu vào sai đã được đối chiếu theo khả năng của đúng đường kết nối; không đổi ngầm danh sách thành khoảng.
- [ ] Measure phụ thuộc ngữ cảnh đã được so nếu có trong hợp đồng: WIDE/NARROW của A100 giữ NET 280 nhưng SHARE lần lượt 280/680 và 1.
- [ ] Hồ sơ tách expected/observed, chênh lệch, giới hạn và đầu mối ngoại lệ; phần thiếu bằng chứng không bị ghi đạt.
- [ ] Phần chỉ tính trên fixture và phần thực thi sandbox có trạng thái riêng; Desktop chưa kiểm service không được dùng làm xác nhận service.
- [ ] Hồ sơ không chứa thông tin xác thực; không thay quyền, sửa nguồn, nới dung sai hoặc bỏ số âm để ép kết quả khớp.

## Tổng kết

Kết luận tốt không chỉ nói “filter chạy được”. Nó nói rõ: **biến nào, trên nguồn nào, bằng đường đọc nào, với giá trị có hiệu lực nào, tạo ra tập và số nào trong điều kiện đã chốt**. Khi thiếu một mắt xích, ghi thiếu bằng chứng; không biến sự thiếu đó thành khẳng định lỗi SAP hoặc khẳng định đã đạt.

## Tài liệu tham khảo

Các nguồn sau là tài liệu chính thức SAP và Microsoft để kiểm tra cơ chế sản phẩm. Fixture, tên query, hợp đồng đầu vào, tỷ trọng và tiêu chí nghiệm thu là thiết kế học tập của bài. Khi triển khai, đối chiếu lại đúng sản phẩm/phiên bản và connector; không dùng cú pháp của một đường kết nối để suy cho đường khác.

1. [SAP Learning — Specifying Details of Variables](https://learning.sap.com/courses/creating-queries-in-sap-bw-4hana/specifying-details-of-variables_f26146d8-cf1a-46db-a628-834f49738b96): kiểu xử lý biến, loại lựa chọn, default và initial member trong BW/4HANA.
2. [Microsoft Learn — Navigate the query objects](https://learn.microsoft.com/en-us/power-query/connectors/sap-bw/navigate-query-objects): tham số BW query trong Navigator và cấp tổng hợp của dữ liệu phẳng.
3. [Microsoft Learn — Transform and filter an SAP BW data set](https://learn.microsoft.com/en-us/power-query/connectors/sap-bw/transform-filter-sap-bw-data): Applied Steps, lọc và dấu hiệu cube/table ở giao diện được mô tả.
4. [Microsoft Learn — Cube.ApplyParameter](https://learn.microsoft.com/en-us/powerquery-m/cube-applyparameter): chữ ký và phạm vi của hàm áp tham số cho cube.
5. [Microsoft Learn — Implementation details](https://learn.microsoft.com/en-us/power-query/connectors/sap-bw/implementation-details): khác biệt của default filter và những hành vi qua giao diện BW cần đối chiếu.
6. [Microsoft Learn — Overview of query evaluation and query folding](https://learn.microsoft.com/en-us/power-query/query-folding-basics): ranh giới thực hiện phép biến đổi ở nguồn và trong engine Power Query.
7. [Microsoft Learn — Connect to SAP Business Warehouse by using DirectQuery](https://learn.microsoft.com/en-us/power-bi/connect-data/desktop-directquery-sap-bw): đặc thù OLAP và giao diện của đường DirectQuery BW.
8. [Microsoft Learn — Edit SAP variables in Power BI](https://learn.microsoft.com/en-us/power-bi/connect-data/service-edit-sap-variables): điều kiện và giới hạn của việc sửa biến theo chế độ/host, không áp dụng mặc nhiên cho Import.
9. [SAP Learning — Working with Variables and Prompts](https://learning.sap.com/courses/creating-workbooks-using-the-sap-analytics-cloud-add-in-for-microsoft-excel/working-with-variables-and-prompts-in-the-sap-analytics-cloud-add-in-for-microsoft-excel_a4486385-f089-4d5c-b4b8-9aa5ae10440e): phạm vi prompt table/workbook và cách hiển thị thành viên trong SAP Analytics Cloud, add-in for Microsoft Excel.
10. [SAP Learning — Implementing Input Parameters](https://learning.sap.com/courses/developing-data-models-with-sap-hana-cloud/implementing-input-parameters_d9107a0d-57a2-46a9-9d9c-97136a4ab3a6): vai trò đầu vào của parameter trong calculation view HANA Cloud.
