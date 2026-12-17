# Chọn SAP Analytics Cloud (SAC) cho báo cáo và lập kế hoạch

> Chọn SAC khi đầu ra cần giúp người dùng đọc, so sánh hoặc chủ động tạo ra các con số có ngữ nghĩa rõ ràng. Một story hiển thị số thực tế chưa phải ứng dụng lập kế hoạch: quyền nhập, phiên bản, phép tính, nơi lưu và quy trình chốt phải được thiết kế và kiểm chứng riêng.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Tách một yêu cầu “xem actual và nhập forecast” thành các đầu ra báo cáo và kế hoạch có điều kiện nghiệm thu khác nhau.
- Chọn hướng truy cập dữ liệu theo độ mới, lịch sử, nơi lưu và khả năng hỗ trợ của từng kiểu kết nối, thay vì mặc định live luôn tốt hơn import.
- Phân biệt story live thông thường, live version trong mô hình SAC và cấu hình seamless planning với SAP Datasphere.
- Thiết kế một trường hợp lập kế hoạch nhỏ có công thức, phiên bản, quyền và phép đối chiếu về chứng từ nguồn.
- Chỉ ra bằng chứng cần có trước khi kết luận người dùng được lập kế hoạch hoặc dữ liệu đã được ghi trở lại hệ thống nghiệp vụ.

Các tên story, mô hình, tài khoản và số liệu trong bài là giả lập để học thiết kế. Bài không xác nhận tenant cụ thể đã có giấy phép, loại mô hình, kết nối hoặc tính năng được nhắc tới. Khi triển khai, phải kiểm tra tài liệu đúng phiên bản và cấu hình thực tế.

## 1. Đừng bắt đầu bằng câu hỏi “SAC có làm dashboard không?”

Câu hỏi hữu ích hơn là: **người dùng sẽ quyết định gì, với con số nào, và có được thay đổi con số đó không?**

Ba yêu cầu dưới đây nhìn giống nhau trên màn hình nhưng có hợp đồng bàn giao khác nhau:

| Yêu cầu | Hành vi người dùng | Kết quả cần chứng minh |
| --- | --- | --- |
| Xem doanh thu đã ghi nhận theo công ty | Lọc, so sánh, đi sâu tìm nguyên nhân | Chỉ tiêu đúng, dữ liệu đúng mốc, quyền đúng và đối chiếu được về nguồn |
| So actual với ngân sách đã duyệt | Đọc hai bộ số, xem chênh lệch | Hai bộ số cùng đơn vị và cấp tổng hợp; ngân sách không bị nhân theo dòng actual |
| Nhập forecast tháng tới theo sản lượng và đơn giá | Nhập giả định, tính, lưu, chia sẻ hoặc công bố | Công thức đúng, phiên bản đúng, phạm vi nhập đúng và thay đổi được kiểm soát |

Một bảng có cột `Actual`, `Budget`, `Forecast` không tự chứng minh cả ba là dữ liệu nhập được. `Budget` có thể là số chỉ đọc lấy từ một hệ thống khác. `Forecast` có thể chỉ là một phép tính hiển thị, chưa được lưu như dữ liệu kế hoạch.

SAC thường là nơi tiêu thụ và tương tác với dữ liệu. Nó không tự sửa nghĩa chỉ tiêu không rõ, khóa chứng từ thiếu, dữ liệu nạp trùng hay sai quyền ở lớp dưới. Nếu nguồn chưa có doanh thu ròng đáng tin, việc đặt biểu đồ lên SAC chỉ làm sai số dễ nhìn hơn.

### 1.1. Chốt một bản mô tả đầu ra trước khi dựng story

Với mỗi yêu cầu, ghi ít nhất:

| Trường | Ví dụ thông tin phải chốt |
| --- | --- |
| Người sử dụng và quyết định | Trưởng kinh doanh điều chỉnh forecast; kế toán xác nhận actual |
| Chỉ tiêu và đơn vị | Doanh thu ròng chưa VAT, triệu VND; sản lượng, đơn vị sản phẩm |
| Cấp chi tiết | Actual: dòng chứng từ; plan: công ty–sản phẩm–tháng–phiên bản |
| Mốc dữ liệu | Actual đã đối soát đến lượt nạp nào; kế hoạch dựa trên baseline nào |
| Nguồn và nơi lưu | Nơi tính actual; nơi giữ plan; hệ thống nào là nguồn chuẩn của từng số |
| Quyền | Ai được đọc, ai được nhập, ai được công bố, ai được mở khóa |
| Bằng chứng hoàn thành | Bộ dữ liệu thử, kết quả mong đợi, tài khoản kiểm thử, log phiên bản |

Không dùng “cập nhật nhanh”, “phân quyền đầy đủ” hay “hỗ trợ planning” như tiêu chí đạt. Hãy đổi thành điều kiện có thể kiểm thử, chẳng hạn actual có mốc nạp hiển thị và người chỉ được công ty A không đọc được dữ liệu thực tế của B qua tổng số hoặc drill.

## 2. Các thành phần cần phân biệt trong phương án SAC

### 2.1. Story là giao diện tiêu thụ, không phải toàn bộ kiến trúc

Một story tập hợp bảng, biểu đồ, bộ lọc và tương tác để trả lời câu hỏi kinh doanh. Muốn biết một ô có thể nhập hay không, phải đi tiếp xuống mô hình, loại phiên bản, phạm vi dữ liệu và quyền. Muốn biết một con số có mới hay không, phải đi tiếp tới đường cập nhật và nguồn.

Hai story có hình thức giống hệt nhau có thể có rủi ro khác nhau:

- Story thứ nhất truy vấn lớp dữ liệu đã chuẩn hóa và áp dụng quyền người dùng.
- Story thứ hai đọc bản sao được cập nhật trước đó, với mô hình quyền riêng.
- Story thứ ba dùng mô hình kế hoạch, có actual chỉ đọc và một phiên bản forecast cho phép thay đổi.

Vì vậy, trong hồ sơ bàn giao phải chỉ rõ story dùng đối tượng nào và đối tượng đó lấy số từ đâu. Không dùng một ảnh chụp màn hình thay cho sơ đồ dòng dữ liệu.

### 2.2. Mô hình phân tích và mô hình kế hoạch không nghiệm thu thay nhau

Đối với báo cáo, cần chỉ tiêu, dimension, phép tổng hợp và khả năng giải thích số. Đối với kế hoạch, còn cần không gian dữ liệu có thể ghi, phiên bản hoặc kịch bản, quy tắc tính và quản trị vòng đời thay đổi.

Mô hình kế hoạch không có nghĩa mọi dữ liệu bên trong đều sửa được. Actual cần được bảo toàn; một ô tổng có thể phụ thuộc cách phân bổ; một vùng có thể bị khóa; tài khoản hiện tại có thể chỉ có quyền đọc. Cũng không được suy ra rằng mọi tính năng planning hỗ trợ trên mọi loại mô hình và kiểu kết nối. Xem tài liệu [Learn About Planning Model Data](https://help.sap.com/docs/SAP_ANALYTICS_CLOUD/00f68c2e08b941f081002fd3691d86a7/bc9f0eb2da1848dd9d3925ec29337e9f.html) khi xác định đối tượng sẽ dùng.

### 2.3. Dữ liệu kế hoạch và kết quả tính trên màn hình là hai thứ khác nhau

Giả sử người dùng đổi tham số tăng trưởng từ 5% lên 8% và biểu đồ thay đổi. Cần hỏi:

1. Đây là mô phỏng tạm hay dữ liệu đã được ghi?
2. Giá trị được lưu ở version nào và tại cấp chi tiết nào?
3. Tải lại trang hoặc người khác mở story có thấy không?
4. Nếu chạy phép tính lại, số cũ bị thay thế hay bị cộng tiếp?
5. Người nhận chốt kế hoạch dựa trên bản nào?

Data action là công cụ tạo các thay đổi dữ liệu có cấu trúc trong mô hình SAC, nhưng một nút có mặt trên story chưa chứng minh kết quả đúng hoặc phù hợp quyền. Trong một thiết kế cụ thể, phải chốt nguồn, vùng đích, tham số, chế độ ghi và phép kiểm tra sau khi chạy. Xem [Get Started with Data Actions for Planning](https://help.sap.com/docs/r/00f68c2e08b941f081002fd3691d86a7/LATEST/en-US/2850221adef14958a4554ad2860ff412.html).

## 3. Chọn đường dữ liệu, đừng chọn chỉ theo chữ “live”

### 3.1. Truy cập live và nhập dữ liệu phục vụ nhu cầu khác nhau

Với đường live được hỗ trợ, truy vấn khai thác dữ liệu ở hệ thống được kết nối thay vì dùng bản sao fact nhập vào SAC theo lượt. Với import, số liệu đã nhập không tự đổi theo mọi thay đổi mới của nguồn; phải có lượt cập nhật tương ứng. Phân loại và khả năng của từng nguồn cần kiểm tra trong [Data Connections](https://help.sap.com/docs/SAP_ANALYTICS_CLOUD/00f68c2e08b941f081002fd3691d86a7/bdf055159cbb4f36b26c93ccb0c56066.html).

Cả hai hướng đều phải giải quyết mốc dữ liệu. Live không đảm bảo dữ liệu nghiệp vụ đã được đối soát, một lớp trung gian đã nạp xong, hay lịch sử chốt sổ được giữ lại. Import không có nghĩa dữ liệu chắc chắn cũ không dùng được: một bản số liệu khóa theo kỳ có thể chính là đầu vào cần thiết cho kế hoạch.

| Câu hỏi thiết kế | Hướng cần xem xét | Bằng chứng bắt buộc |
| --- | --- | --- |
| Cần đọc thay đổi gần nguồn và hạn chế bản sao | Live nếu nguồn và chức năng phù hợp | Kết nối hỗ trợ, kết quả truy vấn, tải nguồn, mốc dữ liệu và quyền |
| Cần giữ nguyên baseline đã chấp nhận | Snapshot hoặc bộ số chốt có định danh, dù giao diện đọc bằng đường nào | Mã baseline, cutoff, phạm vi và khả năng tái lập |
| Cần đưa dữ liệu nguồn vào mô hình kế hoạch | Đường nạp hoặc live data access được hỗ trợ cho mô hình chọn | Mapping, khả năng của nguồn, phiên bản và kết quả đối chiếu |
| Cần nhập và lưu giả định | Đối tượng kế hoạch có thể ghi cùng cấu hình quyền | Nhập–lưu–mở lại–công bố được trong đúng phạm vi |
| Cần đưa plan vào SAP S/4HANA | Một luồng tích hợp đầu ra riêng đã xác nhận | Đích nghiệp vụ, mapping, xử lý lỗi và đọc lại tại S/4HANA |

Các hàng là định hướng thiết kế, không phải cam kết một connector bất kỳ đáp ứng được tất cả. Việc sao lưu baseline cũng không đồng nghĩa bắt buộc sao chép toàn bộ dữ liệu vào SAC; có thể giữ bộ số được version hóa ở lớp dữ liệu phù hợp.

### 3.2. Ba ý nghĩa dễ nhầm của “SAC dùng dữ liệu Datasphere”

**Trường hợp A: story trên kết nối live thông thường tới Datasphere.** SAC có thể tiêu thụ mô hình dữ liệu được Datasphere cung cấp. Tuy nhiên, tài liệu của kiểu kết nối này nêu các giới hạn, trong đó có planning. Kết nối báo cáo thành công không chứng minh một story đã có quyền nhập kế hoạch. Xem [Live Data Connections to SAP Datasphere](https://help.sap.com/docs/SAP_ANALYTICS_CLOUD/00f68c2e08b941f081002fd3691d86a7/ad4281e2875949f0b4d45d1072ff4c38.html).

**Trường hợp B: live data access bằng live version trong mô hình SAC.** Đây là cơ chế khác với story live thông thường. Theo tài liệu, live version là public version chỉ đọc và không nhận data entry; có thể dùng làm đầu vào rồi làm việc trên phiên bản kế hoạch phù hợp. Với Datasphere, cơ chế này gắn với seamless planning. Không đổi nhãn `Actual` thành `Forecast` rồi kết luận fact nguồn đã nhập được. Xem [About Live Data Access](https://help.sap.com/docs/SAP_ANALYTICS_CLOUD/00f68c2e08b941f081002fd3691d86a7/4a573d78d2da4642b6f374d377c2f4a0.html).

**Trường hợp C: seamless planning, lưu dữ liệu mô hình SAC tại Datasphere.** Đây là tích hợp có điều kiện và cần liên kết tenant, không phải tác dụng tự động của một live connection. Tài liệu phân định SAC quản lý mô hình và quy trình kế hoạch, còn Datasphere cung cấp nơi lưu. Phải đối chiếu loại mô hình được hỗ trợ, hạ tầng, vị trí triển khai và điều kiện danh tính trước khi chọn. Xem [Understand SAP Analytics Cloud Planning Data Storage Configuration in SAP Datasphere](https://help.sap.com/docs/SAP_ANALYTICS_CLOUD/59a982027cbd4b81952ab8340f832a1b/6c74bb464c854d6ebd59fa3fee06e14b.html).

Đây không phải ba cấp “tốt hơn” của cùng một công tắc. Mỗi trường hợp có đối tượng, quyền và điều kiện riêng. Cũng không nên biến giới hạn của kết nối live Datasphere thành kết luận “mọi kiểu live SAC đều không planning”; chẳng hạn tài liệu SAC có cơ chế riêng cho BPC embedded. Chỉ chốt khả năng sau khi định danh đúng phương án.

### 3.3. Sơ đồ ra quyết định

```mermaid
flowchart TD
    A["Người dùng cần đầu ra nào?"] --> B{"Chỉ đọc và phân tích?"}
    B -->|Có| C["Chốt chỉ tiêu, mốc dữ liệu và quyền đọc"]
    C --> D{"Nguồn và chức năng hỗ trợ live?"}
    D -->|Có và phù hợp| E["Thử story live cùng tải và quyền nguồn"]
    D -->|Không hoặc cần bản số chốt| F["Thiết kế nạp hoặc snapshot có kiểm soát"]
    B -->|Cần tạo hoặc đổi plan| G["Chốt mô hình, phiên bản và vùng được ghi"]
    G --> H["Chọn nơi lưu và kiểu tích hợp được hỗ trợ"]
    H --> I["Thử công thức, lưu, công bố và khóa"]
    E --> J["Đối chiếu nguồn và nghiệm thu theo vai trò"]
    F --> J
    I --> J
```

Sơ đồ chỉ mô tả quyết định kiến trúc. Việc triển khai còn cần xác minh điều kiện trên tenant và không được lấy sơ đồ làm bằng chứng connector hỗ trợ tính năng.

## 4. Quyền đọc, quyền lập kế hoạch và quy trình chốt là ba lớp khác nhau

### 4.1. Không dùng bộ lọc story làm ranh giới bảo mật

Một bộ lọc mặc định là công ty A chỉ giúp định hướng màn hình. Nếu người dùng đổi bộ lọc hoặc truy cập bằng đường khác mà thấy B, mô hình chưa bảo vệ được phạm vi. Bộ kiểm thử quyền phải kiểm tra fact, tổng số, bảng chi tiết và luồng xuất được cho phép, không chỉ việc story có mở được hay không.

Với dữ liệu live, cần kiểm tra cơ chế xác thực và quyền ở đường nguồn thực tế. Với dữ liệu được nhập hoặc lưu trong mô hình SAC, phải kiểm tra mô hình quyền của bản dữ liệu đó; đừng mặc định quyền nguồn tự lan sang mọi bản sao.

SAC có Data Access Control để giới hạn đọc/ghi theo thành viên dimension, nhưng hiệu lực còn chịu ảnh hưởng bởi role và quyền mô hình. Tài khoản có đặc quyền truy cập toàn bộ không đại diện cho người dùng nghiệp vụ. Tài liệu cũng nêu khác biệt của public/private version và việc bảo vệ fact so với hiển thị master data. Vì vậy, thiết kế quyền phải xét cả chia sẻ private version và thử công bố vào đích, không chỉ kiểm tra một ô nhập. Xem [Set Up Data Access Control](https://help.sap.com/docs/SAP_ANALYTICS_CLOUD/18850a0e13944f53aa8a8b7c094ea29e/b46f2f74aea04c399ccb5c9b1bcc225e.html).

### 4.2. Công bố không tự đồng nghĩa đã phê duyệt

Trong hợp đồng bài này, cần tách các sự kiện:

| Sự kiện | Ý nghĩa nghiệp vụ cần định nghĩa |
| --- | --- |
| Lưu giả định | Người lập còn đang làm việc trên kịch bản |
| Công bố một version | Dữ liệu xuất hiện tại phiên bản đích theo cơ chế được cấu hình |
| Phê duyệt | Người có thẩm quyền chấp nhận một bộ số xác định |
| Khóa | Cơ chế chặn thay đổi theo vùng và quyền đã thiết kế |
| Gửi sang hệ thống khác | Một luồng tích hợp riêng đã nhận và ghi thành công |

Không gắn trạng thái “đã duyệt” chỉ vì người lập đã nhấn publish. Cần biết ai được duyệt, duyệt phạm vi nào, bộ số nào và thay đổi sau duyệt xử lý thế nào.

Data locking hỗ trợ kiểm soát thay đổi ở các giai đoạn kế hoạch và cần thiết lập cùng quyền thích hợp. Không nên mô tả khóa như rào tuyệt đối trước mọi quản trị viên hoặc mọi thao tác; nghiệm thu bằng vai trò nghiệp vụ thông thường, đồng thời quy định quyền ngoại lệ và bằng chứng sử dụng. Xem [Configuring Data Locking](https://help.sap.com/docs/SAP_ANALYTICS_CLOUD/18850a0e13944f53aa8a8b7c094ea29e/e07d46e950794d5a928a9b16d1394de6.html).

## 5. Ví dụ hoàn chỉnh: xem doanh thu và lập forecast tháng kế tiếp

### 5.1. Bối cảnh và dữ liệu đã chốt

Doanh nghiệp giả lập có hai công ty A và B. Kế toán cần báo cáo doanh thu ròng tháng 11; trưởng kinh doanh cần lập forecast tháng 12 theo sản lượng và đơn giá. Tất cả giá trị tiền trong ví dụ là **triệu VND, chưa VAT**, không chuyển đổi tiền tệ.

Baseline `ACT-11-R1` gồm đúng ba dòng đã được đối soát tại một cutoff thống nhất:

| Hệ nguồn | Công ty | Năm tài chính | Chứng từ | Dòng | Loại trong ví dụ | Doanh thu có dấu |
| --- | --- | --- | --- | --- | --- | ---: |
| ERP1 | A | 2026 | INV-A01 | 10 | Hóa đơn | 120 |
| ERP1 | A | 2026 | CR-A02 | 10 | Điều chỉnh giảm | -20 |
| ERP1 | B | 2026 | INV-B01 | 10 | Hóa đơn | 80 |

Đây là bộ dữ liệu học tập, không phải tên CDS view hay cấu trúc bảng chuẩn của SAP. Trong hệ thống thật, người triển khai phải xác minh nguồn trích xuất, khóa và quy tắc hạch toán tương ứng.

Ngân sách đã duyệt `BUD-11-V1` ở cấp công ty–tháng có A = 125, B = 100. Không được join trực tiếp mỗi giá trị ngân sách vào mọi dòng chứng từ rồi cộng lại.

| Công ty | Actual tháng 11 | Budget tháng 11 | Actual − Budget | Actual / Budget |
| --- | ---: | ---: | ---: | ---: |
| A | 120 − 20 = 100 | 125 | -25 | 80% |
| B | 80 | 100 | -20 | 80% |
| Tổng | 180 | 225 | -45 | 80% |

Tỷ lệ tổng được tính lại từ 180 / 225, không cộng hai tỷ lệ 80%. Nếu mẫu số bằng 0, phải áp dụng quy tắc hiển thị được chốt, ví dụ “không áp dụng”, không tự trả 0%.

### 5.2. Hai đầu ra và một ranh giới dữ liệu

Hồ sơ quyết định chọn SAC cho giao diện đọc/so sánh và giao diện kế hoạch, nhưng **không chốt một kiểu kết nối chung cho mọi ô**:

| Mã bàn giao giả lập | Nội dung | Nguồn chuẩn | Khả năng ghi |
| --- | --- | --- | --- |
| `ST-SALES-ACTUAL` | Actual, budget, variance và truy dấu về ba dòng | Baseline actual đã đối soát; budget đã chấp nhận | Chỉ đọc đối với người xem |
| `ST-SALES-FORECAST` | Sản lượng, đơn giá, doanh thu tháng 12 theo công ty và version | Mô hình kế hoạch đã cấu hình | Chỉ vùng forecast được cấp quyền |
| `FC-12-F01` | Phiên bản forecast công bố lần 1 | Dữ liệu kế hoạch tại nơi lưu đã xác nhận | Theo quyền và trạng thái khóa |

Đường actual có thể dùng live đến mô hình phù hợp hoặc đường nạp được kiểm soát sau thử nghiệm. Nếu dùng live version, chính live version vẫn chỉ đọc. Nếu lựa chọn seamless planning, phải có kết quả xác minh điều kiện tích hợp trước; không ghi “đã hỗ trợ” chỉ từ khả năng mở story.

Bộ số `ACT-11-R1` được dùng làm căn cứ so sánh phải có danh tính và cutoff ổn định. Actual hiển thị trên story vận hành có thể thay đổi về sau; nó không được âm thầm thay thế baseline của quyết định forecast đã chốt.

### 5.3. Mô hình đầu vào và phép tính kế hoạch

Đối tượng kế hoạch giả lập dùng khóa nghiệp vụ: `Company + ProductGroup + Month + Version`. Mỗi công ty chỉ có một nhóm sản phẩm `P1` trong ví dụ này. Không dùng grain dòng hóa đơn để nhập kế hoạch tháng.

| Công ty | Nhóm | Tháng | Version | Sản lượng | Đơn giá triệu VND/đơn vị | Doanh thu kế hoạch |
| --- | --- | --- | --- | ---: | ---: | ---: |
| A | P1 | 2026-12 | FC-12-F01 | 1.100 | 0,12 | 132 |
| B | P1 | 2026-12 | FC-12-F01 | 900 | 0,11 | 99 |
| Tổng | | | | 2.000 | Không cộng đơn giá | 231 |

Quy tắc nghiệp vụ:

```text
Revenue(company, group, month, version)
  = Quantity(company, group, month, version)
  * UnitPrice(company, group, month, version)

Revenue_total = SUM(Revenue ở cấp chi tiết kế hoạch)
```

Đây là đặc tả công thức, không phải cú pháp Advanced Formulas có thể dán chạy trong SAC. Khi triển khai, biểu thức và cách lưu hay tính động phải phù hợp loại mô hình, đơn vị và yêu cầu dùng lại kết quả.

Đơn giá tổng không được tính bằng 0,12 + 0,11. Nếu cần chỉ tiêu giá bình quân, với dữ kiện trên phải tính 231 / 2.000 = 0,1155 triệu VND/đơn vị. Nếu sản phẩm khác đơn vị, ngay cả phép tổng sản lượng này cũng phải được xem lại.

Người lập có thể thử một kịch bản riêng rồi chuyển kết quả vào version đích theo cơ chế và quyền được xác nhận. Mục tiêu không phải mô phỏng mọi thao tác giao diện, mà chứng minh toàn bộ vòng: nhập dữ kiện → tính đúng → lưu → mở lại → công bố đúng vùng → khóa/chốt theo hợp đồng. Không có bước nào trong ví dụ tự ghi vào S/4HANA.

### 5.4. Ma trận quyền và kiểm thử đầu-cuối

Các vai trò sau là thiết kế nghiệp vụ của ví dụ, không phải tên role chuẩn SAC. Cần ánh xạ chúng thành quyền cụ thể sau khi chọn đường dữ liệu và mô hình.

| Tài khoản thử | Quyền đọc actual | Quyền kế hoạch công bố | Kết quả mong đợi |
| --- | --- | --- | --- |
| `U-A` | Chỉ A | Được làm việc trong phạm vi forecast A | Actual 100; không đọc fact B; chỉ công bố đích A được cấp |
| `U-B` | Chỉ B | Được làm việc trong phạm vi forecast B | Actual 80; không đọc fact A; chỉ công bố đích B được cấp |
| `U-AB` | A và B | Theo phân công điều phối/chấp nhận | Actual 180; thấy forecast 132 + 99 = 231 ở version công bố |
| `U-0` | Không công ty nào | Không có vùng công bố | Không thấy fact hoặc tổng fact của A/B; không công bố dữ liệu |

Việc các thành viên master data có thể xuất hiện trong hộp chọn là một kiểm tra khác với quyền đọc fact; nếu yêu cầu che cả tên công ty thì phải thiết kế và thử riêng. Không chạy toàn bộ kiểm thử bằng admin rồi kết luận bốn tài khoản đều đúng.

Một bộ bằng chứng nghiệm thu tối thiểu:

| Mã | Thao tác | Kết quả bắt buộc |
| --- | --- | --- |
| T01 | Đối chiếu actual theo baseline | Có ba khóa dòng khác nhau; A=100, B=80, tổng=180 |
| T02 | So actual với budget | A=-25, B=-20, tổng=-45; tỷ lệ tổng=80% |
| T03 | Nhập sản lượng và đơn giá đã cho | Tính A=132, B=99, tổng=231 đúng đơn vị |
| T04 | Lưu và mở lại version làm việc | Dữ kiện và kết quả không mất; có thể nhận diện chính xác version |
| T05 | Công bố vào `FC-12-F01` trong phạm vi cho phép | Người nhận được cấp quyền thấy đúng 231, không thay đổi budget hay actual |
| T06 | Thử công bố sang công ty ngoài quyền | Không tạo được dữ liệu ngoài phạm vi công bố được cấp |
| T07 | Thử sửa vùng đã chốt bằng vai trò thường | Thay đổi không được chấp nhận theo chính sách khóa đã cấu hình |
| T08 | Mở cùng story bằng `U-0` | Không lộ fact qua tổng, bảng chi tiết hoặc đường xuất được cho phép |
| T09 | Tìm forecast trong S/4HANA | Không được tuyên bố có dữ liệu đích nếu chưa triển khai và xác minh luồng tích hợp |

Chụp kết quả trước/sau, danh tính người thử, baseline, version, phạm vi và log cần thiết. Không ghi dữ liệu tài khoản thật hoặc thông tin xác thực vào tài liệu học tập.

### 5.5. Các quyết định thiết kế và lý do

1. **Tách actual khỏi vùng nhập kế hoạch:** nguồn thực tế có thể được đọc và giải thích mà không bị hành vi nhập forecast sửa đổi. Trước khi công bố plan, kiểm tra actual vẫn là 180 trong baseline gốc.
2. **Tổng hợp về cùng grain trước khi so:** actual dòng chứng từ được đưa về công ty–tháng để so budget. Nếu ngân sách A=125 bị lặp trên hai dòng A rồi cộng thành 250, giao diện sẽ cho sai chênh lệch dù actual vẫn đúng.
3. **Giữ baseline và version có danh tính:** có thể giải thích vì sao đội kinh doanh đưa ra forecast 231 tại thời điểm chốt. Nếu actual thay đổi, đánh giá tác động được thực hiện rõ ràng thay vì âm thầm viết lại căn cứ cũ.
4. **Nghiệm thu quyền trên vùng đích công bố:** người dùng thấy ô nhập được không đồng nghĩa họ được công bố cho mọi công ty. Thử đúng tài khoản, đúng public version đích và đúng trạng thái khóa.

### 5.6. Ngoại lệ: actual mới xuất hiện sau khi forecast đã chốt

Sau khi `FC-12-F01` được chấp nhận, nguồn ghi nhận thêm một dòng B = +40 thuộc tháng 11. Story vận hành đọc dữ liệu mới có thể cho A=100, B=120, tổng=220 sau khi đường cập nhật hoàn tất.

Không sửa lùi `ACT-11-R1` thành 220 mà vẫn giữ nguyên nhãn. Quy trình bài tập yêu cầu:

- Giữ bằng chứng baseline cũ 180 của lần chốt đầu.
- Tạo baseline mới `ACT-11-R2` có bốn dòng và tổng 220 sau đối soát.
- Ghi nhận báo cáo nào dùng R1, báo cáo nào dùng R2; tránh so budget/forecast với actual không rõ mốc.
- Người có trách nhiệm quyết định có cần reforecast hay không. Nếu có, tạo version mới và giữ quan hệ với bản trước theo quy trình đã chọn.

Khoản +40 là điều chỉnh actual, không tự động là giả định tăng doanh thu tháng 12. Cần lý do kinh doanh trước khi đổi sản lượng, đơn giá hay version kế hoạch.

## 6. Khi nào chọn SAC, khi nào chưa đủ điều kiện chốt

Có cơ sở chọn SAC khi tổ chức cần một lớp trải nghiệm phân tích hoặc kế hoạch thống nhất, trong khi dữ liệu, quyền và đầu ra có thể được mô hình hóa và kiểm chứng trên phương án được hỗ trợ.

Chưa nên kết luận chỉ từ một bản demo nếu:

- Chỉ tiêu của các bộ phận còn khác nhau nhưng story đang dùng chung tên.
- Nguồn chưa giải thích được tổng, chưa giữ dấu điều chỉnh hoặc thiếu khóa phân biệt dòng.
- Yêu cầu lịch sử cần baseline nhưng phương án chỉ đọc trạng thái hiện tại.
- Chưa xác định user nào cần loại quyền/tính năng nào và liệu tenant đã đáp ứng hay chưa.
- Nhầm một live connection báo cáo với một mô hình nhập kế hoạch.
- Chưa có nơi lưu và cơ chế khôi phục/chỉnh sửa phiên bản được chấp nhận.
- Yêu cầu phải ghi forecast vào chứng từ hoặc đối tượng SAP khác nhưng chưa có luồng tích hợp đích.

Phương án chưa qua cổng không có nghĩa loại bỏ SAC. Nó có nghĩa đầu việc tiếp theo là kiểm chứng điều kiện còn thiếu, không phải tiếp tục trang trí story để che khoảng trống.

## 7. Lỗi thường gặp và cách sửa

| Cách làm sai | Hệ quả | Cách sửa có thể kiểm tra |
| --- | --- | --- |
| Chọn live rồi bỏ mọi thông tin cutoff | Người đọc nhầm số hiện tại với số đã chốt kỳ | Hiển thị mốc và định danh baseline; thử dữ liệu đến muộn |
| Kết nối live Datasphere thành công nên cam kết nhập plan | Gặp giới hạn sau khi story đã làm xong | Định danh kiểu mô hình/tích hợp planning và thử nhập–lưu–công bố trước |
| Gọi mọi actual là live version | Hồ sơ không chỉ ra cơ chế truy cập thật | Phân biệt story live, bản actual nhập và live data access trong mô hình |
| Nhân budget theo số dòng actual khi join | Chênh lệch sai nhưng actual có thể vẫn đúng | Chốt grain; tổng hợp về cùng cấp và thử công ty có nhiều dòng |
| Cho phép nhập dữ liệu rồi gọi là “đã duyệt” | Bộ số chưa được chấp nhận vẫn dùng làm chính thức | Tách lưu, công bố, phê duyệt và khóa bằng tiêu chí riêng |
| Dùng filter công ty hoặc thử bằng admin để chứng minh an toàn | Rò dữ liệu qua tổng, drill hoặc quyền đặc biệt | Thử role nghiệp vụ thường, tài khoản ngoài phạm vi và vùng công bố đích |
| Tính doanh thu bằng tổng sản lượng nhân tổng đơn giá | Không còn đúng các dòng kế hoạch | Tính tại grain gốc rồi cộng; chỉ giá bình quân mới dùng công thức riêng |
| Publish SAC rồi báo đã ghi về S/4HANA | Quy trình sau kế hoạch sử dụng dữ liệu chưa tồn tại ở đích | Chỉ công nhận tích hợp khi có đọc lại đối tượng đích và kết quả xử lý lỗi |

## 8. Bài thực hành

### Bài 1. Tách hợp đồng đầu ra

Phòng tài chính yêu cầu: “Mỗi sáng xem actual đã chốt tối hôm trước, so với budget và cho trưởng đơn vị nhập forecast tháng sau.” Dữ liệu actual đã có ở kho dữ liệu; budget được phê duyệt và chỉ đọc; chưa có mô hình kế hoạch.

Lập ba bản ghi đầu ra, chỉ rõ người dùng, nguồn chuẩn, khả năng ghi, mốc dữ liệu và một phép kiểm thử đạt/không đạt. Không được kết luận tất cả dùng chung live connection.

### Bài 2. Kiểm tra phép tổng hợp

Actual của A gồm +90 và -10; actual của B là +60, cùng đơn vị triệu VND. Budget theo công ty là A=100, B=80.

Tính actual, chênh lệch và tỷ lệ actual/budget theo công ty và toàn bộ. Giải thích kết quả sai nào xuất hiện nếu budget A lặp trên hai dòng actual rồi cộng. Nêu grain đúng để so sánh.

### Bài 3. Tìm khoảng trống planning

Đội dự án có một story live tới Datasphere, xem được actual. Người dùng muốn nhập trực tiếp vào live version, nhấn publish và kỳ vọng dữ liệu tự xuất hiện trong S/4HANA. Chưa có biên bản xác minh mô hình planning, nơi lưu hoặc tích hợp đích.

Chỉ ra ít nhất ba suy luận không hợp lệ. Viết các cổng kiểm chứng phải qua trước khi cam kết giải pháp, gồm một kiểm thử đầu-cuối về dữ liệu kế hoạch.

### Bài 4. Lập kế hoạch và xử lý thay đổi sau chốt

Một kịch bản giả lập có A=500 đơn vị, giá 0,2 triệu VND; B=800 đơn vị, giá 0,15 triệu VND. Chỉ `U-A` được công bố forecast A. Public version `F1` đã chốt và vùng dữ liệu của nó đã được khóa theo cấu hình kiểm thử; sau đó có thêm actual mới +30 thuộc kỳ làm baseline.

Tính doanh thu kế hoạch A/B/tổng. Đề xuất kết quả kiểm thử khi `U-A` công bố sang B và khi cố sửa F1 bằng vai trò thông thường. Giải thích vì sao +30 không tự động được cộng vào forecast và cách ghi nhận baseline mới.

## 9. Câu hỏi tự kiểm tra

1. Vì sao một story có cột Forecast chưa chứng minh đã bàn giao chức năng lập kế hoạch?
2. Live connection có tự giữ lại con số cuối tháng mà người dùng đã nhìn thấy hay không?
3. Story live Datasphere, live version và seamless planning khác nhau ở điểm thiết kế nào?
4. Vì sao công bố version và ghi forecast vào S/4HANA là hai kết quả khác nhau?
5. Vì sao thử nhập thành công trong private version bằng tài khoản quản trị chưa chứng minh người lập được công bố forecast cho mọi công ty?

## 10. Đáp án gợi ý

<details>
<summary>Đáp án bài thực hành</summary>

**Bài 1:** Một hồ sơ đầu ra mẫu có thể chốt ba bản ghi sau. Đây là thiết kế đề xuất cho đề bài, không phải bằng chứng đã cấu hình tenant.

| Đầu ra | Người dùng | Nguồn chuẩn và khả năng ghi | Mốc dữ liệu | Phép thử đạt/không đạt |
| --- | --- | --- | --- | --- |
| Actual đã chốt | Kế toán và người xem tài chính | Bộ actual đã đối soát trong kho; người xem chỉ đọc | Cutoff cuối ngày trước, có mã baseline và lượt nạp | Đạt nếu tổng bằng chi tiết nguồn cùng cutoff; không đạt nếu một dòng đến sau làm đổi baseline cũ không có version mới |
| So actual–budget | Người phụ trách ngân sách | Actual ở kho và bản budget đã phê duyệt; cả hai chỉ đọc trong đầu ra này | Actual gắn baseline của lượt chốt; budget gắn mã phiên bản và kỳ tương ứng | Đạt nếu đưa về cùng công ty–kỳ rồi tính chênh lệch, budget không nhân theo số dòng actual; ngược lại là không đạt |
| Forecast tháng sau | Trưởng đơn vị và người nhận kế hoạch được cấp quyền | Mô hình kế hoạch cần xây dựng; chỉ vùng forecast được ghi/công bố, không sửa actual hoặc budget | Tháng dự báo, version làm việc và version đích, baseline làm căn cứ | Đạt nếu nhập–lưu–mở lại–công bố đúng vùng, người nhận thấy đúng số; không đạt nếu mất dữ kiện hoặc công bố sang đơn vị ngoài quyền |

Việc actual đã ở kho không quyết định luôn nơi lưu hay đường cập nhật của forecast. Với dòng thứ ba, chưa có mô hình planning nên phải kiểm chứng đường tích hợp, nơi lưu và quyền trước khi cam kết; không điền “live connection” như một lời giải chung cho ba đầu ra.

**Bài 2:** A actual=80, variance=-20, tỷ lệ=80%; B actual=60, variance=-20, tỷ lệ=75%. Tổng actual=140, budget=180, variance=-40, tỷ lệ=140/180≈77,78%. Nếu A budget bị lặp, A budget thành 200 và tổng thành 280; variance tổng sai thành -140. Đưa actual về công ty–kỳ trước khi so budget tại cùng grain. Không lấy trung bình đơn giản 80% và 75% làm tỷ lệ tổng.

**Bài 3:** Kết nối báo cáo không chứng minh planning được hỗ trợ; live version không nhận data entry; publish không chứng minh đã có luồng ghi vào S/4HANA. Cần xác minh loại mô hình/đường tích hợp được hỗ trợ, nơi lưu, quyền và giấy phép, vòng đời version, công thức và vùng đích. Thử nhập một kịch bản nhỏ, lưu, mở lại, công bố bằng user hợp lệ và kiểm tra user khác thấy đúng. Tích hợp S/4HANA chỉ qua khi đọc lại đúng đối tượng đích và xác nhận không sửa actual ngoài phạm vi.

**Bài 4:** A=100, B=120, tổng=220 triệu VND. `U-A` không công bố được vào phạm vi B; người dùng thường không sửa được vùng F1 bị khóa theo chính sách đã cấu hình. Khoản +30 là thay đổi actual, chưa phải bằng chứng đổi sản lượng hoặc giá tương lai. Giữ baseline cũ, tạo baseline mới sau đối soát và xin quyết định reforecast; nếu cần sửa kế hoạch thì làm trên version mới theo quy trình, không âm thầm viết lại F1.

</details>

<details>
<summary>Đáp án câu hỏi tự kiểm tra</summary>

**Câu 1:** Cột có thể chỉ đọc hoặc chỉ là tính toán hiển thị. Cần chứng minh nơi ghi, công thức, version, quyền, lưu và quy trình công bố/chấp nhận.

**Câu 2:** Không. Live là cách truy cập; muốn giữ số lịch sử phải có thiết kế baseline hoặc dữ liệu version hóa với cutoff và phạm vi xác định.

**Câu 3:** Story live tiêu thụ mô hình nguồn để báo cáo; live version đưa một bộ số live chỉ đọc vào mô hình SAC theo cơ chế live data access; seamless planning là tích hợp lưu dữ liệu kế hoạch SAC ở Datasphere với điều kiện cấu hình riêng. Không thể thay ba tên cho nhau khi chốt khả năng nhập.

**Câu 4:** Công bố thay đổi ở version đích trong giải pháp planning. Ghi về S/4HANA còn cần một luồng tích hợp, mapping và kết quả xác minh tại hệ thống đó; không được coi publish là giao dịch đích đã hoàn tất.

**Câu 5:** Quyền quản trị có thể vượt phạm vi kiểm soát của người dùng nghiệp vụ. DAC cũng phân biệt việc mô phỏng trong private version với ghi thay đổi vào public version: nhập thử ngoài vùng được ghi không chứng minh có quyền công bố vùng đó. Phải thử bằng tài khoản người lập thông thường, version đích và công ty cụ thể, kiểm tra cả vùng được phép lẫn ngoài quyền.

</details>

## 11. Checklist nghiệm thu phương án SAC

- [ ] Đầu ra báo cáo và đầu ra kế hoạch có tiêu chí riêng, không dùng ảnh story để nghiệm thu cả hai.
- [ ] Chỉ tiêu, dấu, tiền tệ, đơn vị và grain đã được xác nhận.
- [ ] Kiểu truy cập dữ liệu được định danh và đã kiểm tra khả năng theo nguồn/phiên bản thực tế.
- [ ] Baseline, cutoff và phương án dữ liệu đến muộn đủ rõ để tái lập số đã chốt.
- [ ] Phép so actual/budget không nhân số kế hoạch theo dòng chứng từ.
- [ ] Mô hình, version và nơi lưu forecast được xác định; vòng nhập–lưu–công bố đã thử.
- [ ] Quyền đọc, quyền công bố và quyền ngoại lệ được kiểm tra bằng tài khoản phù hợp.
- [ ] Có quyết định riêng về luồng tích hợp ra hệ thống khác; không cam kết write-back từ thao tác publish.
- [ ] Dữ liệu đến sau ngày chốt tạo baseline có định danh mới; không âm thầm đổi căn cứ forecast đã chấp nhận.
- [ ] Trường hợp mẫu số bằng 0, cách tổng hợp đơn giá và quyền sửa vùng đã khóa đều có kết quả mong đợi rõ ràng.

## 12. Tài liệu tham khảo

Các nguồn sau dùng để xác minh khả năng sản phẩm; ví dụ và tiêu chí nghiệm thu trong bài là thiết kế học tập. Trước triển khai, chọn đúng phiên bản tài liệu, loại tenant, mô hình, kết nối và điều kiện giấy phép của hệ thống thực tế.

1. [SAP Analytics Cloud — Data Connections](https://help.sap.com/docs/SAP_ANALYTICS_CLOUD/00f68c2e08b941f081002fd3691d86a7/bdf055159cbb4f36b26c93ccb0c56066.html): tra các loại kết nối và điều kiện theo nguồn; không suy khả năng từ tên live/import.
2. [SAP Analytics Cloud — Live Data Connections to SAP Datasphere](https://help.sap.com/docs/SAP_ANALYTICS_CLOUD/00f68c2e08b941f081002fd3691d86a7/ad4281e2875949f0b4d45d1072ff4c38.html): xác minh giới hạn của đường story live thông thường tới Datasphere, gồm giới hạn planning.
3. [SAP Analytics Cloud — About Live Data Access](https://help.sap.com/docs/SAP_ANALYTICS_CLOUD/00f68c2e08b941f081002fd3691d86a7/4a573d78d2da4642b6f374d377c2f4a0.html): phân biệt live version chỉ đọc với dữ liệu phiên bản kế hoạch có thể nhập.
4. [SAP Analytics Cloud — Understand Planning Data Storage Configuration in SAP Datasphere](https://help.sap.com/docs/SAP_ANALYTICS_CLOUD/59a982027cbd4b81952ab8340f832a1b/6c74bb464c854d6ebd59fa3fee06e14b.html): kiểm tra liên kết tenant, phân chia trách nhiệm và điều kiện seamless planning.
5. [SAP Analytics Cloud — Learn About Planning Model Data](https://help.sap.com/docs/SAP_ANALYTICS_CLOUD/00f68c2e08b941f081002fd3691d86a7/bc9f0eb2da1848dd9d3925ec29337e9f.html): tra cách làm việc với dữ liệu planning và các ngoại lệ theo nguồn/mô hình.
6. [SAP Analytics Cloud — Get Started with Data Actions for Planning](https://help.sap.com/docs/r/00f68c2e08b941f081002fd3691d86a7/LATEST/en-US/2850221adef14958a4554ad2860ff412.html): tìm hiểu thao tác biến đổi dữ liệu kế hoạch có cấu trúc.
7. [SAP Analytics Cloud — Set Up Data Access Control](https://help.sap.com/docs/SAP_ANALYTICS_CLOUD/18850a0e13944f53aa8a8b7c094ea29e/b46f2f74aea04c399ccb5c9b1bcc225e.html): kiểm tra phạm vi đọc/ghi, quan hệ với quyền đặc biệt và khác biệt public/private version.
8. [SAP Analytics Cloud — Configuring Data Locking](https://help.sap.com/docs/SAP_ANALYTICS_CLOUD/18850a0e13944f53aa8a8b7c094ea29e/e07d46e950794d5a928a9b16d1394de6.html): tra cơ chế khóa vùng dữ liệu và quyền vận hành trong chu kỳ kế hoạch.

Chọn SAC thành công không chỉ là mở được story. Người nhận phải biết số đến từ đâu, tại mốc nào, được phép làm gì và chứng minh được cả số báo cáo lẫn thay đổi kế hoạch.
