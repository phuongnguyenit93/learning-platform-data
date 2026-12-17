# Chọn Excel hoặc công cụ BI theo khả năng giữ ngữ nghĩa

> **Trọng tâm bài học:** Chọn đường tiêu thụ Excel hoặc BI bằng bằng chứng rằng chỉ tiêu, cấp tổng hợp, thời điểm và phạm vi người dùng vẫn đúng khi thay cách xem. **Nguyên tắc cốt lõi:** Chốt hợp đồng ngữ nghĩa trước, kiểm các cổng bắt buộc bằng cùng dữ kiện và chỉ quyết định công cụ sau khi biết quy tắc nào giữ tại nguồn, quy tắc nào phải tái dựng và phần nào chưa chứng minh được.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Mô tả một đường tiêu thụ bằng đối tượng nguồn, client, connector, mode, danh tính hiệu lực và bản sao dữ liệu.
2. Phân loại quy tắc cần giữ tại nguồn, tái dựng có kiểm chứng, loại khỏi phạm vi hoặc chưa chứng minh.
3. Tính lại margin, distinct và tồn cuối kỳ từ fixture; phát hiện sai subtotal, trộn tiền và sai ngày chốt.
4. Thiết kế phép thử qua lá, node, tổng, kỳ và hai persona mà không mở rộng quyền hay lấy thêm dữ liệu thật.
5. Đánh giá khả năng giữ ngữ nghĩa của BW Query và Datasphere analytic model theo đúng tài liệu sản phẩm và đường kết nối.
6. Lập quyết định ưu tiên PoC có điều kiện, kèm expected/observed, ngoại lệ và trách nhiệm nghiệm thu.

Một bảng Excel và một biểu đồ BI có thể cùng hiện doanh thu 560 USD nhưng trả hai tỷ suất lợi nhuận khác nhau. Nguyên nhân có thể nằm ở cách cộng lại tỷ lệ, ở tập dòng đã tải, ở phạm vi người dùng hoặc ở truy vấn nguồn. Quyết định công cụ phải dựa vào khả năng giữ đúng câu hỏi nghiệp vụ qua những thay đổi đó, không chỉ dựa vào việc kết nối được hay biểu đồ đẹp.

Trong chương **Excel và BI ngoài SAP** của `SAP_DATA_ANALYTICS`, bài này bắt đầu sau khi giao diện kết nối đã được xác minh. Ta lựa chọn đường tiêu thụ dữ liệu từ một lớp phân tích đã quản trị, rồi thiết kế bằng chứng để kiểm tra Excel, add-in hoặc công cụ BI còn giữ đúng số liệu và phạm vi quyền của lớp đó. Đây là công việc nối chứng từ SAP với báo cáo, không phải bài hướng dẫn cài đặt connector hay đánh giá mọi tính năng của Excel và Power BI.

Sau bài học, bạn cần giải thích được vì sao một tỷ lệ, một số khách hàng phân biệt và một số tồn cuối kỳ đòi hỏi ba cách tổng hợp khác nhau; lựa chọn được nơi chịu trách nhiệm tính chúng; và viết được quyết định có điều kiện cùng bộ kiểm thử để người khác xác nhận lại.

Toàn bộ tên query, người dùng, công ty, chứng từ, thời gian chốt và số tiền trong bài là **giả lập**. Các bảng kỳ vọng được tính từ dữ liệu công bố bên dưới; không phải kết quả đã chạy trên BW/4HANA, Datasphere, SAC hay Power BI. Không có thao tác cấp quyền, truy cập hệ SAP thật hoặc xuất dữ liệu thật trong bài.

## 1. Đơn vị cần lựa chọn là một đường tiêu thụ

### 1.1. “Dùng Excel” chưa đủ mô tả kiến trúc

Một workbook có thể chứa bảng dán tĩnh, Power Query, PivotTable từ dữ liệu đã nhập, hoặc bảng của add-in truy vấn một đối tượng phân tích. Cùng mở bằng Excel nhưng các đường này có nơi tính tổng, cách refresh, cách xác định người dùng và cách lưu dữ liệu khác nhau.

Hãy mô tả một lựa chọn bằng bộ thông tin sau:

| Thành phần | Câu hỏi phải trả lời | Ví dụ giả lập |
|---|---|---|
| Đối tượng nguồn | Đọc query đã định nghĩa chỉ tiêu hay đọc dữ liệu quan hệ? | BW Query `Q_FIN_COMPARE`, không phải bảng vật lý bên dưới |
| Client | Tên sản phẩm và thành phần nào thực sự đọc dữ liệu? | Excel + SAP Analysis for Microsoft Office, không chỉ ghi Excel |
| Đường truy vấn | Connector/giao diện và chế độ nào đã xác minh hỗ trợ? | Power BI + SAP BW connector + Import hoặc DirectQuery |
| Nơi tính chỉ tiêu | Nguồn, semantic model đích hay công thức từng ô? | Margin được tính lại từ tử/mẫu tại cấp đang xem |
| Danh tính hiệu lực | Hệ nguồn thực sự nhận người dùng nào? | Người xem được ánh xạ hoặc tài khoản refresh đã phê duyệt |
| Bản sao | Dữ liệu nào nằm trong workbook/cache/model đích? | Có thể lưu số và khóa đã tải, dù kết nối ban đầu là live |
| Thời điểm | Đọc snapshot, lần refresh và trạng thái chốt nào? | Snapshot S1, năm 2026, kỳ 011 |
| Kiểm soát | Ai giữ định nghĩa và kiểm tra khi nguồn thay đổi? | Chủ query và chủ báo cáo cùng ký bộ test |

Không suy ra kết luận “giữ toàn bộ ngữ nghĩa SAP” từ tên một connector. Một giao diện có thể mang được giá trị nhưng không mang đầy đủ thứ tự tính, cấu trúc phân cấp, quy tắc tổng, biến hoặc định dạng của công cụ nguồn.

### 1.2. Phân biệt khả năng sản phẩm và bằng chứng của báo cáo

Tài liệu sản phẩm cho biết một đường **có thể được hỗ trợ trong những điều kiện nhất định**. Bộ kiểm thử của báo cáo cho biết một cấu hình cụ thể **đã hoặc chưa đáp ứng hợp đồng nghiệp vụ**. Hai loại bằng chứng không thay thế nhau.

Ví dụ, SAP giới thiệu Analysis for Microsoft Office là công cụ Excel để điều hướng kết quả BW Query. Đây là một ứng viên hợp lý khi người dùng đang làm việc với BW Query; thông tin đó chưa xác nhận workbook của bạn có đúng biến, đúng quyền và đúng tổng. Xem [SAP Learning: Presenting Analytics](https://learning.sap.com/courses/getting-started-building-an-on-premise-data-warehouse-using-sap-bw-4hana/presenting-analytics_f8fbddf3-e23e-436f-b5e6-3e4f3fb51b9b).

## 2. Hợp đồng ngữ nghĩa trước khi so công cụ

Ngữ nghĩa trong bài là tập quy tắc làm cho một số có ý nghĩa: nó đo gì, trên đối tượng nào, đơn vị nào, tại cấp nào, vào thời điểm nào và đối với người nào. Không chỉ tên cột hoặc mô tả đẹp.

| Lớp hợp đồng | Nội dung cần ghi | Bằng chứng nên thử |
|---|---|---|
| Phạm vi | Công ty, năm/kỳ, loại bản ghi, snapshot, trạng thái | Đổi kỳ có chủ đích; kiểm tra một dòng ngoài phạm vi |
| Cấp chi tiết | Khóa dòng trước tổng hợp; khóa nhóm đầu ra | Số dòng, số khóa và đường truy về chứng từ |
| Chỉ tiêu cộng được | Tử/mẫu và chiều được phép cộng | Tổng nhóm so với tập dòng cùng điều kiện |
| Chỉ tiêu không cộng được | Tỷ lệ, distinct count, tồn tại thời điểm | Bỏ một chiều hoặc gộp nhiều kỳ |
| Đơn vị | Currency/unit; quy tắc chuyển đổi nếu có | Hai đồng tiền; một đơn vị khác; cấm tổng vô nghĩa |
| Cấu trúc chiều | Khóa, caption, hierarchy, phiên bản/ngày tham chiếu | Hai mã cùng tên; đổi node; mức chưa gán |
| Biến và bộ lọc | Giá trị bắt buộc, mặc định, xử lý rỗng, nơi áp dụng | Không nhập biến; đổi giá trị; kiểm tra tiêu đề và dữ liệu |
| Quyền | Phạm vi mong đợi của từng persona và đường xác thực | Tài khoản/phạm vi kiểm thử được phê duyệt |
| Trạng thái dữ liệu | Độ mới, lần refresh thành công, dữ liệu thiếu | Refresh lỗi; một kỳ chưa đủ dữ liệu |
| Trình bày | Dấu, scale, số lẻ, định dạng và trạng thái không xác định | So giá trị nền với giá trị hiển thị |

Một yêu cầu như “giống báo cáo SAP” chưa đủ rõ. Phải chỉ ra đối tượng nguồn và điều kiện so. Hai công cụ cùng mang tên Doanh thu nhưng một bên đọc query đã hạn chế giao dịch, bên kia đọc một view rộng hơn thì chưa đang trả lời cùng một câu hỏi.

### 2.1. Giữ nguyên, tái dựng hay chấp nhận mất

Với từng thành phần, chọn một trong bốn trạng thái:

- **Giữ tại nguồn:** kết quả ở cấp cần xem vẫn được tính bởi lớp nguồn đã quản trị, và client không cộng lại sai sau đó.
- **Tái dựng tại đích:** có đặc tả, dữ liệu đủ chi tiết, người sở hữu và kiểm thử tương đương. Không gọi là tự động kế thừa.
- **Không dùng trong sản phẩm này:** loại khỏi phạm vi một cách minh bạch, chẳng hạn workbook chỉ có doanh thu cộng được, không có tồn cuối kỳ.
- **Chưa chứng minh:** tài liệu hoặc PoC chưa xác nhận được; không đánh dấu đạt vì một ảnh chụp trông đúng.

Quyết định tái dựng một chỉ tiêu không tự cho phép lấy thêm dữ liệu khách hàng hoặc dữ liệu ngoài quyền. Nếu dữ liệu đủ để tính không được phép đưa ra đích, cần giữ phép tính tại lớp được phê duyệt hoặc thay thiết kế.

### 2.2. Luồng quyết định có cổng kiểm chứng

```mermaid
flowchart TD
    A["Chốt loại đối tượng và nguồn SAP"] --> B["Viết hợp đồng ngữ nghĩa và phạm vi quyền"]
    B --> C["Chọn các đường client và mode được hỗ trợ"]
    C --> D["Kiểm dữ liệu đủ cho từng phép tính"]
    D --> E{"Có đủ thông tin được phép?"}
    E -->|"Không"| F["Giữ phép tính tại nguồn hoặc thu hẹp sản phẩm"]
    F --> C
    E -->|"Có"| G["Thử lá, node, tổng và đổi kỳ"]
    G --> H["Kiểm danh tính, bản sao và trạng thái refresh"]
    H --> I{"Qua đủ các cổng G1 đến G5?"}
    I -->|"Không"| J["Ghi lỗi và thiết kế lại, không phân phối"]
    J --> C
    I -->|"Có"| K["So trải nghiệm và chi phí đã xác nhận"]
    K --> L["Lập quyết định cùng bằng chứng nghiệm thu"]
```

Nhánh thiếu thông tin không có nghĩa là mặc nhiên nhập thêm dữ liệu chi tiết. Nếu quyền hoặc chính sách không cho phép đưa dữ kiện cần tính ra client, phải đổi vị trí tính hoặc phạm vi sản phẩm. Trong case dưới đây, các cổng và expected đã được thiết kế nhưng runtime chưa chạy; sơ đồ không biểu thị rằng bất kỳ sản phẩm nào đã qua nghiệm thu.

## 3. Những đường tiêu thụ nên phân biệt

### 3.1. BW Query và công cụ phân tích đa chiều

SAP Analysis for Microsoft Office là một add-in khác với SAP Analytics Cloud, add-in for Microsoft Excel. SAP mô tả chúng cho các nhu cầu và nguồn khác nhau; không nên gọi chung là “SAP Excel add-in” trong quyết định. Chọn đúng tên và đối chiếu bộ yêu cầu hệ thống của phiên bản triển khai. Xem [SAP Learning: Selecting the Right Add-in for Microsoft Office](https://learning.sap.com/courses/creating-workbooks-using-the-sap-analytics-cloud-add-in-for-microsoft-excel/selecting-the-right-add-in-for-microsoft-office_a17168d8-ff86-45ce-beac-639ffe5dd1d7).

Khi query BW là nơi định nghĩa chỉ tiêu đã được duyệt, ứng viên đầu tiên có thể là workbook điều hướng chính query đó. Người thiết kế vẫn phải kiểm tra tính toán bổ sung trong workbook, hàng tổng, biến và phạm vi của từng người dùng. Một công thức Excel nằm cạnh bảng có thể không tự đổi theo dữ liệu như người viết mong đợi.

### 3.2. Datasphere analytic model không đồng nghĩa với view quan hệ

SAP Datasphere analytic model có các khái niệm như calculated/restricted measures, exception aggregation, hierarchy, variables và currency conversion. Một bảng phẳng gồm các cột số không tự mang theo toàn bộ tập quy tắc đó. Đây là lý do cần ghi rõ loại đối tượng đang tiêu thụ, không chỉ ghi tên space. Xem [SAP Learning: Working with Analytic Models](https://learning.sap.com/courses/exploring-sap-datasphere-1/working-with-analytic-models_c7cf24f2-5b59-4fe4-b992-08dc0376f294).

Tài liệu SAP mô tả đường tiêu thụ Datasphere analytic models trong Excel qua SAP Analytics Cloud, add-in for Microsoft Excel và kết nối live từ SAC. Cùng tài liệu phân biệt đường này với Analysis for Microsoft Office; không suy rằng hai add-in dùng thay nhau cho mọi analytic model. Xem [Consume Data in Microsoft Excel via an SAP Add-In](https://help.sap.com/docs/SAP_DATASPHERE/43509d67b8b84e66a30851e832f66911/ef6e226fc32e48a5b3655fdb1102c0d5.html).

Với một dự án Datasphere, hãy dựng lại danh sách ứng viên theo đúng đối tượng và tài liệu hiện hành của nó. Không bê nguyên kết luận cho BW Query ở case bên dưới sang một Datasphere SQL view, analytic model hoặc sản phẩm dữ liệu trong SAP Business Data Cloud. Tên nền tảng phân phối không chứng minh client đã nhận được tầng ngữ nghĩa cần dùng.

### 3.3. Power BI Import và DirectQuery là hai hợp đồng khác nhau

Microsoft mô tả Import của SAP BW trả một tập phẳng theo các đối tượng đã chọn, sau đó các visual có thể tính trên dữ liệu cache. Với DirectQuery, nguồn được truy vấn khi cần dữ liệu cho visual; vẫn có cơ chế refresh/cache cần xem xét. Vì vậy, đổi từ Import sang DirectQuery là thay đường thực thi và điều kiện kiểm thử, không phải bật một nhãn “đúng SAP”. Xem [Import vs. DirectQuery for SAP BW](https://learn.microsoft.com/en-us/power-query/connectors/sap-bw/import-vs-directquery).

Ứng viên Import cần trả lời: đã nhập đúng mức nào, còn tử/mẫu không, có đủ khóa để tính lại distinct không, snapshot được lưu ra sao và ai kiểm soát quyền trên bản sao? Ứng viên DirectQuery cần trả lời: đang đọc đúng query nào, danh tính nào đến nguồn, biến nào áp dụng và giá trị tổng/đặc tính nào không đi qua giao diện như công cụ SAP?

Không dùng chế độ kết nối làm bằng chứng duy nhất cho một trong các câu hỏi đó.

## 4. Các phép thử làm lộ mất ngữ nghĩa

### 4.1. Thay cấp xem chứ không chỉ so một ô

Một số chỉ tiêu chỉ lộ lỗi khi người dùng bỏ chiều khỏi hàng hoặc xem subtotal. Khi kiểm thử, giữ cùng dữ liệu và quyền, rồi lần lượt:

1. Xem doanh thu và giá vốn theo trung tâm chi phí.
2. Bỏ trung tâm chi phí, xem lại tỷ suất ở công ty.
3. Thêm khách hàng hoặc thay mức hierarchy nếu đã được phép.
4. Chọn hai kỳ thay vì một kỳ, kiểm tra số tồn cuối kỳ.
5. Thêm một loại tiền khác nhưng chưa quy đổi.
6. Đổi persona trong phạm vi kiểm thử được phê duyệt.

Một công cụ trả đúng số lá nhưng cộng sai subtotal chưa đạt. Ngược lại, hai ô tổng bằng nhau chưa chứng minh các dòng và phân bổ chiều bên dưới giống nhau.

### 4.2. Chỉ tiêu nào phải đi cùng đủ thông tin

| Chỉ tiêu | Đầu vào tối thiểu cho hợp đồng của bài | Cách tính ở cấp đang xem | Cách tái tổng hợp sai |
|---|---|---|---|
| Doanh thu | Giá trị có dấu, currency, kỳ và khóa phạm vi | SUM trong cùng currency/phạm vi | Cộng USD và EUR, bỏ credit note |
| Lợi nhuận | Doanh thu và giá vốn nhất quán dấu | SUM(Revenue) - SUM(Cost) | Đổi dấu một vế vì muốn số dương |
| Margin % | Tổng doanh thu và tổng giá vốn tại cùng cấp | (Revenue - Cost) / Revenue; mẫu 0 thì không xác định | SUM/AVERAGE các tỷ lệ lá |
| Khách hàng phân biệt | Khóa khách hàng trong phạm vi định nghĩa, hoặc dịch vụ nguồn tính đúng ở mỗi cấp | Đếm tập khóa duy nhất tại cấp đó | SUM số distinct theo trung tâm |
| Tồn cuối kỳ | Snapshot hợp lệ theo từng nhà máy và ngày chốt yêu cầu | Chọn đúng snapshot rồi cộng theo chiều được phép | SUM mọi ngày hoặc MAX số lượng |
| Tổng hierarchy | Cấu trúc đã chốt, membership duy nhất cho case, measure đúng quy tắc | Tính trên tập lá của node bằng đúng measure | Cộng cả dòng node và lá trong bản xuất |

Bảng này là **đặc tả của tình huống học tập**, không phải tuyên bố một chức năng bất kỳ đã được cấu hình sẵn trong query SAP của bạn. Một dự án thật phải đọc định nghĩa nguồn và xác nhận lại với chủ nghiệp vụ.

### 4.3. Những khác biệt được nhà cung cấp nêu rõ

Microsoft liệt kê các khác biệt của SAP BW connector: local calculations của BEx có thể không đi qua MDX; định dạng/đơn vị, default filter và hierarchy có những giới hạn riêng. Do đó, cần đọc mục liên quan cho đúng Implementation và mode, không suy từ kết nối thành công rằng đầu ra giống Analysis for Office. Xem [Implementation details](https://learn.microsoft.com/en-us/power-query/connectors/sap-bw/implementation-details).

Hệ quả thiết kế cho bài này là tạo ca thử có thể phân biệt phạm vi, phép tính và đơn vị. Không chữa sai số bằng cách nhân/chia một hệ số sau khi nhìn kết quả, hoặc đổi sang nguồn rộng hơn để làm tổng khớp. Nếu phải tái dựng một quy tắc ở đích, ghi rõ nó và kiểm thử lại thay vì che khác biệt dưới tên measure cũ.

## 5. Sản phẩm mẫu: lựa chọn công cụ cho bộ báo cáo kiểm soát

### 5.1. Yêu cầu và đối tượng giả lập

Nhóm kiểm soát có hai đối tượng phân tích giả lập trên một lớp BW đã quản trị:

- `Q_FIN_COMPARE`: doanh thu, giá vốn, margin và số khách hàng phân biệt.
- `Q_STOCK_COMPARE`: số lượng tồn cuối kỳ theo nhà máy.

Đây là tên học tập, không phải query SAP chuẩn. Cả hai có snapshot S1, năm tài chính 2026 và biến kỳ. Trong riêng fixture này, kỳ 011 ánh xạ tháng 11 và kỳ 012 ánh xạ tháng 12; không áp dụng ánh xạ đó cho một fiscal year variant khác.

Người dùng cần:

- Bản kiểm soát hàng tháng trong Excel, có thể thay kỳ và mở/đóng hierarchy đã chốt.
- Kết quả truy vết được về khóa chứng từ hoặc snapshot giả lập, không sửa dữ liệu nguồn.
- Margin và distinct đúng ở cả trung tâm lẫn công ty; tồn không cộng qua ngày.
- Không có tổng tiền khác currency khi chưa quy đổi.
- Hai persona có phạm vi khác nhau được kiểm tra độc lập.
- Chỉ phân phối bản sao khi đã xác nhận quyền lưu và người được nhận; không coi workbook là kênh chia sẻ tự do.

Nguồn hiện đã có query được duyệt là giả định thiết kế của case. Nếu một dự án chưa có query như vậy, phải dành công việc tạo/duyệt lớp ngữ nghĩa, không bỏ qua nó bằng việc chọn front end trước.

### 5.2. Fixture chứng từ tám dòng

Mọi dòng có `SRC=SYN`, `CLIENT=100`, `YEAR=2026`, `SNAPSHOT=S1`, `STATE=POSTED`. Khóa dòng đầy đủ là `(SRC, CLIENT, COMPANY, YEAR, DOC_ID, ITEM_ID)`. `CC` chỉ có nghĩa trong công ty. Các số tiền là đơn vị tiền đầy đủ, không phải nghìn; giá vốn cùng quy ước dấu với doanh thu. R05 là khoản điều chỉnh giảm có dấu, không phải dòng trùng cần xóa.

| ROW_ID | COMPANY | PERIOD | DOC_ID | ITEM_ID | CC | CUSTOMER | CURRENCY | REVENUE | COST |
|---|---|---|---|---|---|---|---|---:|---:|
| R01 | A100 | 011 | D001 | 10 | CC01 | C01 | USD | 100 | 70 |
| R02 | A100 | 011 | D002 | 10 | CC01 | C02 | USD | 300 | 180 |
| R03 | A100 | 011 | D003 | 10 | CC02 | C02 | USD | 100 | 90 |
| R04 | A100 | 011 | D004 | 10 | CC02 | C03 | USD | 100 | 50 |
| R05 | A100 | 011 | D005 | 10 | CC02 | C03 | USD | -40 | -20 |
| R06 | B200 | 011 | D001 | 10 | CC01 | C04 | EUR | 200 | 140 |
| R07 | A100 | 012 | D006 | 10 | CC01 | C01 | USD | 150 | 90 |
| R08 | A100 | 012 | D007 | 10 | CC02 | C02 | USD | 50 | 40 |

Trong case, `CUSTOMERS_DISTINCT` đếm khóa `(COMPANY, CUSTOMER)` có ít nhất một dòng trong phạm vi đã chọn, kể cả dòng điều chỉnh. Đây là quy tắc học tập công bố rõ; không mặc định là định nghĩa khách hàng hoạt động của mọi doanh nghiệp. Không có NULL trong khóa, revenue hoặc cost của fixture gốc.

D001 của A100 và B200 là hai chứng từ khác nhau vì khác công ty. CC01 của hai công ty cũng không phải một thành viên toàn cục. Tám dòng có tám khóa khác nhau; hai khoản doanh thu 100 của R03 và R04 đều hợp lệ.

### 5.3. Caption và hierarchy giả lập

| COMPANY | CC | CC_TEXT | HIERARCHY | VERSION | REFERENCE_DATE | PARENT_NODE |
|---|---|---|---|---|---|---|
| A100 | CC01 | Kinh doanh | H_MGMT | V2026 | 2026-11-30 | N_BAC |
| A100 | CC02 | Kinh doanh | H_MGMT | V2026 | 2026-11-30 | N_BAC |
| B200 | CC01 | Kinh doanh | H_MGMT | V2026 | 2026-11-30 | N_QUOCTE |

`N_BAC` và `N_QUOCTE` là hai node dưới gốc `N_ALL`. Trong fixture, mỗi lá thuộc đúng một node và không có tổng hợp trùng membership. Phiên bản/ngày tham chiếu cố định dùng cho toàn bộ phép so hiện tại; không suy rằng hierarchy thực chỉ có một tầng hoặc luôn bất biến theo thời gian.

Nếu chỉ nhập `CC_TEXT`, A100/CC01 và A100/CC02 đều thành “Kinh doanh”. Báo cáo có thể vô tình gộp hai thành viên và không còn kiểm tra được tỷ lệ lá. Giữ cặp khóa công ty/trung tâm, còn text chỉ dùng hiển thị. Khi xuất cả node và lá, phải gắn loại dòng; không nạp tất cả như giao dịch độc lập.

### 5.4. Fixture snapshot tồn

Đơn vị của tất cả dòng là `EA`, mã vật tư `M01`, công ty `A100`, năm 2026 và snapshot S1. Khóa là `(COMPANY, PLANT, MATERIAL, SNAP_DATE, SNAPSHOT)`. Đây là bảng trạng thái tại thời điểm, không phải bảng nhập/xuất phát sinh.

| STOCK_ROW | PLANT | PERIOD | SNAP_DATE | QUANTITY |
|---|---|---|---|---:|
| S01 | P01 | 011 | 2026-11-29 | 100 |
| S02 | P02 | 011 | 2026-11-29 | 80 |
| S03 | P01 | 011 | 2026-11-30 | 120 |
| S04 | P02 | 011 | 2026-11-30 | 70 |
| S05 | P01 | 012 | 2026-12-30 | 110 |
| S06 | P02 | 012 | 2026-12-30 | 60 |
| S07 | P01 | 012 | 2026-12-31 | 130 |
| S08 | P02 | 012 | 2026-12-31 | 65 |

Hợp đồng kỳ 011 yêu cầu đúng ngày chốt 2026-11-30 cho cả hai nhà máy. Kỳ 012 yêu cầu 2026-12-31. Nếu một nhà máy thiếu ngày chốt, kết quả kiểm soát là **chưa đầy đủ**, không tự lùi sang ngày gần nhất. Nếu chọn cả 011–012 để xem số tồn tại cuối phạm vi, ngày chốt là cuối kỳ 012; muốn xem từng tháng thì hiển thị từng tháng riêng.

Đây là một quy tắc tồn cuối kỳ được xác định tường minh. Khi triển khai bằng exception aggregation hoặc logic khác ở hệ nguồn/đích, phải xác nhận đúng thứ tự “chọn thời điểm theo nhóm rồi tổng hợp” và cách xử lý thiếu dữ liệu; không chọn một hàm LAST chỉ vì tên hàm có vẻ phù hợp.

## 6. Kết quả chuẩn để thử công cụ

### 6.1. Doanh thu, margin và distinct của kỳ 011

Với A100, kỳ 011, USD, S1, chỉ có R01–R05. Margin hiển thị bốn chữ số sau dấu thập phân của phần trăm; việc làm tròn chỉ phục vụ hiển thị sau khi tính từ tổng chưa làm tròn.

| Phạm vi | Dòng/khóa | Revenue USD | Cost USD | Profit USD | Margin % | Customers distinct |
|---|---:|---:|---:|---:|---:|---:|
| A100 / CC01 | 2 | 400 | 250 | 150 | 37.5000% | 2 |
| A100 / CC02 | 3 | 160 | 120 | 40 | 25.0000% | 2 |
| A100 / tổng | 5 | 560 | 370 | 190 | 33.9286% | 3 |

Các phép tính quan trọng:

```text
Margin(A100) = (560 - 370) / 560
             = 190 / 560
             = 0.339285714285...
             = 33.9286% khi hiển thị.

SUM(margin hai trung tâm)     = 37.5% + 25% = 62.5%   [sai hợp đồng]
AVERAGE(margin hai trung tâm) = (37.5% + 25%) / 2
                             = 31.25%                [sai hợp đồng]

Khách hàng CC01 = {C01, C02}
Khách hàng CC02 = {C02, C03}
Khách hàng A100 = hợp của hai tập = {C01, C02, C03}, có 3.
Cộng 2 + 2 = 4 không phải số khách hàng phân biệt của công ty.
```

Không phải mọi tổng của distinct đều sai: nếu hai tập thật sự rời nhau thì chúng tình cờ bằng. Vì vậy, phải giữ trường hợp C02 xuất hiện ở cả hai trung tâm trong bộ test; một bộ dữ liệu chỉ có khách hàng rời nhau sẽ không phát hiện lỗi này.

Với persona được phép cả A100 và B200, kết quả tiền kỳ 011 vẫn phải tách:

| COMPANY | CURRENCY | Dòng/khóa | REVENUE | COST | PROFIT | MARGIN |
|---|---|---:|---:|---:|---:|---:|
| A100 | USD | 5 | 560 | 370 | 190 | 33.9286% |
| B200 | EUR | 1 | 200 | 140 | 60 | 30.0000% |

Số `760` từ 560 USD cộng 200 EUR không phải doanh thu hợp lệ có một đơn vị. Case chưa định nghĩa tỷ giá, loại tỷ giá, ngày quy đổi hoặc đồng tiền đích, nên không được tự dựng tổng chung hay tỷ suất chung từ các số tiền trộn đó.

### 6.2. Kiểm tra đổi kỳ và cộng phạm vi hợp lệ

Khi đổi A100 từ kỳ 011 sang 012, dữ liệu phải chuyển sang R07–R08: 2 dòng, revenue 200 USD, cost 130 USD, profit 70 USD, margin 35%, distinct 2. Việc chỉ đổi nhãn tiêu đề thành “012” trong khi còn 560 USD là lỗi, dù refresh không báo lỗi kỹ thuật.

Nếu hợp đồng cho phép cộng doanh thu của cả hai kỳ, A100 có 7 dòng, revenue 760 USD, cost 500 USD, profit 260 USD và margin `260/760 = 34.2105%`. Distinct vẫn là 3, vì C01 và C02 ở kỳ 012 đã có trong kỳ 011. Không cộng 3 và 2 thành 5, cũng không lấy trung bình margin hai tháng.

### 6.3. Tồn cuối kỳ và thứ tự tổng hợp

| Phạm vi cần xem | Tính đúng | Giá trị đúng | Giá trị sai dễ gặp |
|---|---|---:|---|
| Cuối kỳ 011 | P01 ngày 30/11 + P02 ngày 30/11 | 190 EA | SUM cả 4 snapshot = 370 EA |
| Cuối kỳ 012 | P01 ngày 31/12 + P02 ngày 31/12 | 195 EA | SUM cả 4 snapshot = 365 EA |
| Cuối phạm vi 011–012 | Cùng số cuối kỳ 012 | 195 EA | Cộng hai số cuối tháng = 385 EA |
| Kỳ 011, lấy MAX mỗi nhà máy | Không đúng quy tắc ngày chốt | Không chấp nhận | MAX P01 120 + MAX P02 80 = 200 EA |

Tổng toàn bộ tám snapshot là 735 EA, nhưng không phải số tồn tại bất kỳ ngày chốt nào trong hợp đồng. Một visual mặc định SUM trên cột `QUANTITY` có thể tạo số này nếu không có measure hoặc lớp nguồn kiểm soát thời gian.

Đối với thiếu S04, bộ dữ liệu còn một snapshot đúng ngày cho P01 nhưng thiếu P02. Không báo số tồn cuối kỳ là 120 hoặc tự lấy 80 của ngày 29. Ghi `INCOMPLETE`, giữ ngoại lệ P02/ngày 30/11 và chờ dữ liệu/định nghĩa được xác nhận; tổng được phép công bố chưa xác định.

## 7. Xem bản xuất có đủ để tái dựng không

### 7.1. E1: bản phẳng tổng hợp theo trung tâm

Giả sử một đường Import chỉ đưa ra hai dòng A100/011/USD ở mức trung tâm:

| COMPANY | PERIOD | CURRENCY | CC | REVENUE | COST | MARGIN_PCT | CUSTOMERS_DISTINCT |
|---|---|---|---|---:|---:|---:|---:|
| A100 | 011 | USD | CC01 | 400 | 250 | 37.5 | 2 |
| A100 | 011 | USD | CC02 | 160 | 120 | 25 | 2 |

Từ E1, có thể tính margin công ty đúng vì còn revenue và cost cộng được. Chỉ lấy cột `MARGIN_PCT` để tạo SUM/AVERAGE là chọn sai phép tính, không phải chứng minh Import không thể làm đúng margin.

Từ E1, **không đủ thông tin để tính distinct công ty bằng cách cộng hai số 2**. Hai dòng E1 không cho biết hai trung tâm dùng chung C02. Nhiều tập khách hàng khác nhau có thể tạo cùng E1 nhưng cho distinct toàn công ty khác nhau. Không thể khôi phục phần giao của các tập chỉ bằng cách đổi hàm tổng trên hai số đó.

Các phương án hợp lệ gồm:

- Để lớp nguồn trả distinct ở mỗi cấp/phạm vi cần xem qua đường hỗ trợ.
- Thiết kế một sản phẩm dữ liệu có thông tin đủ để tính, nhưng chỉ nếu được duyệt về nội dung, quyền và lưu trữ; không mặc nhiên xuất mã khách hàng thật.
- Bỏ distinct khỏi sản phẩm E1 và ghi rõ giới hạn. Không đặt tên `Customers` cho một cột thực chất là tổng số distinct theo trung tâm.

### 7.2. Công thức minh họa không thay cho lớp ngữ nghĩa

Trên **fixture tổng hợp được phép dùng trong bài**, nếu đã nhập tám dòng nguồn vào bảng Excel tên `T_SALES`, đặt B2 = `A100`, B3 = chuỗi `011`, B4 = `USD`, có thể kiểm tra tử/mẫu như sau. Tên hàm và dấu phân cách dùng dạng tiếng Anh; bản Excel theo locale khác có thể cần dấu chấm phẩy/tên hàm tương ứng.

```excel
B6: =SUMIFS(T_SALES[REVENUE],T_SALES[COMPANY],B2,T_SALES[PERIOD],B3,T_SALES[CURRENCY],B4)
B7: =SUMIFS(T_SALES[COST],T_SALES[COMPANY],B2,T_SALES[PERIOD],B3,T_SALES[CURRENCY],B4)
B8: =IF(B6=0,NA(),(B6-B7)/B6)
```

B6/B7 phải ra 560/370 và B8 lưu giá trị khoảng 0.3392857143; định dạng phần trăm bốn số lẻ thì hiện 33.9286%. Không nhân thêm 100 rồi lại áp định dạng phần trăm. `NA()` là cách minh họa để không trình bày tỷ lệ không xác định như 0%; sản phẩm thực phải chốt rõ trạng thái/hiển thị mong muốn.

Các công thức trên không triển khai distinct, hierarchy, tồn cuối kỳ, biến query hay phân quyền. Chúng cũng chỉ đúng hợp đồng minh họa khi bảng chỉ chứa snapshot S1/năm 2026/trạng thái POSTED như đã cho. Nếu dữ liệu thật có thêm năm hoặc snapshot, phải thêm đầy đủ điều kiện phạm vi. `SUMIFS` hay slicer không phải biện pháp ngăn người nhận xem các dòng khác đã có trong workbook.

Không nhân rộng một số ô minh họa thành hàng trăm công thức rời rồi gọi đó là lớp ngữ nghĩa tương đương. Nếu quyết định tái dựng, cần một định nghĩa dùng chung, phiên bản, chủ sở hữu và kiểm thử hồi quy theo hợp đồng; đây là chi phí của phương án, không phải tính năng miễn phí của việc tải được bảng.

### 7.3. E2: khi lấy chi tiết hơn cũng chưa tự đúng

Một bản chi tiết có đủ customer key cho phép tính distinct trong phạm vi được duyệt, nhưng còn phải kiểm tra grain và join. Nếu join mô tả tạo hai dòng cho C02, doanh thu có thể bị nhân dù distinct vẫn là 3. Nếu khử trùng theo số tiền 100, có thể mất một giao dịch hợp lệ.

Bộ kiểm soát E2 cần số dòng, số khóa dòng, độ phủ hai chiều và giá trị theo khóa trước khi chấp nhận các measure. Việc thêm dữ liệu chi tiết chỉ giải quyết một điều kiện đủ thông tin; không tự giải quyết tính đúng của mô hình và không tự mở rộng quyền xuất dữ liệu.

## 8. Biến, hierarchy, quyền và cache trong cùng một phép so

### 8.1. Giá trị prompt phải xuất hiện trong hồ sơ

Với case gốc, hồ sơ truy vấn ghi năm 2026, kỳ 011, snapshot S1, company theo persona, H_MGMT/V2026/ngày tham chiếu 2026-11-30 và không quy đổi tiền. Nếu một giá trị được cố định bởi thiết kế thì ghi là cố định, không giả làm tham số người dùng có thể đổi.

Thử hai bước riêng:

1. Tại lần mở đầu, xác minh biến bắt buộc/mặc định được xử lý theo đặc tả. “Không thấy popup” không chứng minh biến mất nếu nó đã được xác định hợp lệ theo cơ chế khác.
2. Khi người dùng có quyền đổi kỳ, thực sự đổi 011 sang 012, làm mới và kiểm tra tập khóa, số tiền lẫn metadata. Ghi riêng trạng thái cũ, lỗi và kết quả mới.

Microsoft mô tả biến của BW Query xuất hiện dưới dạng tham số trong quy trình điều hướng phù hợp. Điều đó không bảo đảm mọi cơ chế biến tùy biến hay cách điều khiển sau khi phát hành đều giống nhau; phải kiểm tra đúng mode và client. Xem [Navigate the query objects](https://learn.microsoft.com/en-us/power-query/connectors/sap-bw/navigate-query-objects).

### 8.2. Hierarchy phải giữ danh tính và membership

Trên A100/011/USD, node N_BAC gồm hai lá CC01 và CC02. Revenue của node là 560; margin của node là 33.9286%, không phải 62.5%; distinct của node là 3, không phải 4. Việc hiển thị đúng hai mức chưa đủ nếu chỉ tiêu ở node được cộng sai.

Hãy kiểm tra: khóa lá còn tách được không, node nào chứa lá nào, phiên bản/ngày tham chiếu có cố định không, các lá chưa gán được trình bày thế nào, và có đang cộng cả node lẫn lá không. Nếu bản xuất chỉ có cột đường dẫn được tái dựng, mô tả đó là mô hình hierarchy ở đích và kiểm chứng membership; không khẳng định nó thừa hưởng mọi đặc tính phân cấp SAP.

### 8.3. Hai persona không cần có cùng tổng

| Persona giả lập | Phạm vi được duyệt trong case | Kết quả tài chính kỳ 011 phải thấy | Điều không được thấy |
|---|---|---|---|
| U_A | Chỉ A100 | 5 dòng, USD 560/370; margin 33.9286%; distinct 3 | Dòng hoặc tổng B200/EUR |
| U_AB | A100 và B200 | 6 dòng; hai nhóm tiền tệ như mục 6.1 | Tổng tiền trộn USD/EUR được trình bày như một đại lượng hợp lệ |

Các persona là mô phỏng, không có credential. Ở PoC thật, chỉ dùng tài khoản kiểm thử/phạm vi đã được phê duyệt. Đọc khác tổng có thể là hành vi đúng của quyền. Không nâng quyền U_A, đổi sang tài khoản quản trị hoặc dùng kết nối rộng hơn chỉ để làm hai ảnh chụp trùng nhau.

Microsoft phân biệt danh tính của người tương tác với báo cáo DirectQuery khi SSO được cấu hình và danh tính dùng cho refresh. Vì vậy, cần chứng minh đường danh tính thực tế thay vì chỉ nhìn người đăng nhập giao diện Power BI. Xem [Overview of single sign-on for on-premises data gateways](https://learn.microsoft.com/en-us/power-bi/connect-data/service-gateway-sso-overview).

Với Import, quyền ở nguồn được áp dụng cho lần lấy dữ liệu theo danh tính hiệu lực của lần đó. Bản sao ở đích cần cơ chế kiểm soát riêng đã được duyệt cho người xem và quyền tải/xuất; không mặc định rằng quyền nguồn tự được chạy lại cho từng người mở bản sao. Đây là điều kiện thiết kế phải kiểm tra trước phân phối, không phải hướng dẫn cấu hình quyền trong bài này.

### 8.4. Live không có nghĩa workbook không chứa số liệu

Phân biệt ba mốc: snapshot nghiệp vụ, lần truy vấn/refresh thành công và lúc người xem mở báo cáo. Một workbook còn giá trị đã hiển thị hoặc một file xuất tĩnh vẫn có thể tồn tại sau khi lần truy cập nguồn kết thúc. Vì vậy, kiểm tra quyền lưu, nội dung lưu và người nhận cho chính sản phẩm bàn giao.

Ví dụ độc lập: giả sử snapshot S2 đã được chủ nguồn xác nhận làm R02 tăng revenue từ 300 lên 320, cost giữ nguyên. A100/011/USD khi ấy có revenue 580, cost 370, profit 210, margin `210/580 = 36.2069%`. Một bản Import còn S1 với 560 không nhất thiết tính sai; nó sai yêu cầu nếu bị trình bày là S2 đã refresh thành công.

Khi refresh lỗi, giữ nhãn mốc dữ liệu cũ và trạng thái lỗi; không cập nhật nhãn “đã mới” rồi giữ số cũ. Ca S2 tách riêng, không ghi đè hoặc cộng thêm vào fixture S1 dùng ở các mục khác.

## 9. Đánh giá ba phương án bằng điều kiện bắt buộc

### 9.1. Đừng cho điểm bù trừ lỗi ngữ nghĩa hoặc quyền

Các tiêu chí sau là cổng bắt buộc của case:

| Mã | Cổng | Đạt khi nào? |
|---|---|---|
| G1 | Đúng đối tượng và điều kiện hỗ trợ | Đường tiêu thụ, phiên bản và loại đối tượng được xác minh |
| G2 | Đúng phép tính ở mọi cấp yêu cầu | Tỷ lệ, distinct, tồn và đơn vị qua đủ bộ test |
| G3 | Đúng phạm vi người dùng và bản sao | U_A/U_AB cùng các phép xuất/lưu được kiểm tra theo chính sách |
| G4 | Đúng biến, hierarchy và mốc dữ liệu | Điều khiển có tác dụng thực và trạng thái được ghi rõ |
| G5 | Có chủ sở hữu và bằng chứng tái lập | Tài liệu, tham số, kết quả, ngoại lệ và trách nhiệm thay đổi đầy đủ |

Chỉ sau khi qua các cổng mới so trải nghiệm, chi phí giấy phép/vận hành đã được xác nhận, thời gian đáp ứng và công sức bảo trì. Bài không cung cấp giá, kết quả benchmark hoặc kết luận công cụ nào luôn rẻ hơn/nhanh hơn. Một lỗi quyền không được bù bằng biểu đồ tốt; một distinct sai không được bù bằng refresh nhanh.

### 9.2. Ma trận quyết định dự kiến, chưa phải biên bản runtime

| Phương án | Lợi thế đối với case | Nghĩa vụ để đạt | Kết luận thiết kế hiện tại |
|---|---|---|---|
| A. Excel + Analysis for Microsoft Office đọc hai BW Query | Phù hợp nhu cầu workbook kiểm soát và điều hướng query đã quản trị | Đúng nguồn/phiên bản; test tổng/biến/hierarchy/quyền và dữ liệu lưu trong workbook | Ưu tiên làm PoC cho bản kiểm soát tháng; chưa nghiệm thu sản xuất |
| B. Power BI Import từ E1 hai dòng trung tâm | Có tử/mẫu đủ để dựng lại margin; dữ liệu phẳng dễ dùng cho mục tiêu bị giới hạn | E1 thiếu thông tin distinct công ty và không có hợp đồng tồn; quyền/cache/lưu trữ cần thiết kế riêng | Không đạt phạm vi đầy đủ hiện tại; không phát hành như sản phẩm tương đương |
| C. Power BI DirectQuery tới đúng BW Query qua đường hỗ trợ | Có thể giữ nhiều phép hỏi tổng tại nguồn thay vì cộng lại E1 | Xác minh giới hạn giao diện, measures, biến, hierarchy, SSO/gateway và thử ở dịch vụ người dùng thực tế | Ứng viên cho dashboard nếu PoC qua tất cả cổng; không tự đạt chỉ nhờ DirectQuery |

Đây là đánh giá từ hợp đồng và dữ kiện fixture, không phải báo cáo đã chạy ba sản phẩm. Phương án B có thể được thiết kế lại: lấy kết quả distinct phù hợp từ nguồn hoặc có dữ liệu đủ và được phép cùng semantic model đích đã duyệt. Khi đó nó là **B2 với phạm vi, kiểm soát và chi phí khác**, phải chạy lại ma trận chứ không kế thừa dấu đạt của B.

Với nguồn thay thành Datasphere analytic model, cần thiết kế một ma trận mới, trong đó xem xét đúng SAC add-in cho Excel hoặc đường client được hỗ trợ của đối tượng đó. Không chọn Analysis for Office cho analytic model chỉ vì A là ứng viên ưu tiên trong case BW.

### 9.3. Hồ sơ quyết định mẫu đã điền

```text
DECISION_ID: DEC-FIN-01 (giả lập)
MỤC ĐÍCH: bộ kiểm soát tháng, người dùng làm việc trong Excel.
NGUỒN: Q_FIN_COMPARE và Q_STOCK_COMPARE, snapshot S1.
PHẠM VI: năm 2026; kỳ 011; H_MGMT/V2026/ngày tham chiếu 2026-11-30.
QUYỀN: U_A chỉ A100; U_AB gồm A100 và B200; không mở quyền.

ƯU TIÊN THIẾT KẾ: thử phương án A trên môi trường được phê duyệt.
LÝ DO:
1. Query nguồn là nơi đã quản trị các định nghĩa cần dùng.
2. Nhu cầu chính là workbook kiểm soát và điều hướng, chưa phải dashboard rộng.
3. Tránh tái dựng distinct/tồn khi E1 không có đủ thông tin.
4. Giữ trách nhiệm nguồn/đích và điều kiện chia sẻ rõ ràng.

ĐÃ CÓ: fixture, công thức, bảng kết quả kỳ vọng và bộ test ngữ nghĩa.
CHƯA CÓ: cấu hình triển khai, kết quả runtime, kiểm quyền và benchmark thực.
LOẠI B HIỆN TẠI: E1 không chứng minh distinct cấp công ty, thiếu hợp đồng tồn.
GIỮ C: ứng viên dashboard; phải qua cùng cổng về số, quyền và trạng thái.
ĐIỀU KIỆN CHẤP NHẬN: G1–G5 đạt với bằng chứng, không có lỗi bắt buộc chưa đóng.
NGOẠI LỆ: thiếu snapshot ngày chốt thì INCOMPLETE; không fallback im lặng.
TRẠNG THÁI: quyết định ưu tiên PoC, KHÔNG phải phê duyệt đưa vào sản xuất.
```

Bản quyết định đủ để giao việc tiếp: chủ query xác nhận ngữ nghĩa; chủ client triển khai theo đường hỗ trợ; người kiểm thử so expected/observed; người quản trị xác nhận danh tính và phạm vi; chủ nghiệp vụ chốt điều kiện chấp nhận. Không cần gửi dữ liệu thật hoặc quyền quản trị để hiểu nhiệm vụ này.

### 9.4. Vì sao sản phẩm mẫu chọn các ranh giới này?

Bộ sản phẩm đầu-cuối gồm hợp đồng mục 2, hai fixture ở mục 5, kết quả chuẩn mục 6, ma trận phương án và quyết định DEC-FIN-01 ở mục 9 cùng bảng test mục 10. Đây là đầu ra có thể giao cho nhóm PoC, không phải một ảnh chụp hay nhận xét chọn công cụ thiếu điều kiện. Bốn quyết định thiết kế cần bảo vệ bằng lập luận là:

1. **Tách nơi tính khỏi tên công cụ.** E1 đủ revenue/cost để tái tính margin nhưng thiếu tập khóa cho distinct công ty. Vì vậy, đánh giá từng measure theo dữ kiện thực có, không kết luận Import luôn sai hoặc luôn đúng. Quyết định loại B hiện tại đến từ thiếu thông tin cho phạm vi đầy đủ, không đến từ thương hiệu.
2. **Thử thay cấp xem bằng dữ kiện có phần giao.** C02 xuất hiện ở hai trung tâm, còn tồn P02 giảm trước ngày chốt. Hai đặc điểm này làm lộ SUM distinct và MAX tồn sai; nếu chọn dữ liệu chỉ tăng hoặc khách hàng luôn rời nhau, phép thử có thể đạt giả.
3. **Giữ ranh giới dữ liệu như một điều kiện thiết kế.** Quyết định A/C vẫn phải thử danh tính và phần dữ liệu lưu/xuất; đường live hoặc SSO chỉ có ý nghĩa trong cấu hình đã xác minh. Không dùng U_AB thay U_A hoặc lấy customer key thật ngoài phạm vi để vá B.
4. **Tách ưu tiên PoC khỏi nghiệm thu sử dụng.** DEC-FIN-01 cho phép người đọc biết nên thử gì trước, nhưng chưa có observed/runtime. Điều kiện G1–G5 ngăn trải nghiệm đẹp hoặc một ô tổng trùng trở thành lý do phân phối sớm.

Các điều kiện đầu-cuối sau cho biết lúc nào phải giữ hoặc thay quyết định. Mỗi dòng dùng fixture gốc hoặc biến thể độc lập được nêu, không cộng dồn:

| Đầu vào đã chốt (Given) | Phép kiểm (When) | Đầu ra và quyết định bắt buộc (Then) |
|---|---|---|
| A100/011/USD/S1 và query đã chọn đúng | So chi tiết, trung tâm và tổng công ty | 5 khóa; 560/370/190 USD; margin tổng 33.9286%; distinct 3; các tỷ lệ lá không được cộng thành tổng |
| Chỉ có E1 hai dòng, không có tập khách hàng | Đánh giá khả năng tái dựng đủ sản phẩm | Margin có thể thiết kế từ tử/mẫu; distinct công ty chưa xác định từ E1; không duyệt B cho phạm vi đầy đủ |
| Chọn cuối phạm vi 011–012, tồn đủ ngày chốt | Đọc đúng snapshot 31/12 rồi cộng P01 và P02 | 195 EA; không 385 hay 735 EA; giữ phân biệt giao dịch phát sinh và số trạng thái |
| Biến thể thiếu S04, các dòng khác giữ nguyên | Kiểm độ phủ nhà máy tại ngày chốt 30/11 | INCOMPLETE; giữ ngoại lệ P02/ngày 30/11; không tự lấy S02 hoặc công bố 120 như tồn đủ |
| U_A dùng sản phẩm dự kiến phân phối | Kiểm danh tính hiệu lực và nội dung được phép lưu/xuất | Không có dữ liệu B200 ngoài quyền; nếu chưa có bằng chứng thì G3 chưa đạt và chưa phân phối |

Khi một cổng chưa đạt, hồ sơ ghi cổng nào, expected nào, observed hoặc phần chưa chạy, người phụ trách và điều kiện thử lại. Ca thiếu snapshot chỉ chứng minh ngoại lệ dữ liệu theo hợp đồng; chưa chứng minh client gây thiếu. Ca E1 không đủ thông tin là giới hạn của sản phẩm E1 đã xác định; đổi nó thành B2 phải phát hành lại phạm vi và bộ test, không sửa nhãn trạng thái cũ.

## 10. Bộ kiểm thử nghiệm thu có thể giao lại

Dưới đây là test design. Cột quan sát để trống cho đến khi thực sự chạy trên môi trường được phép. Không điền “PASS” chỉ bằng việc chép expected sang observed.

| Test | Thao tác/điều kiện độc lập | Expected | Observed hiện tại |
|---|---|---|---|
| T01 | A100/011/USD/S1 | 5 dòng/5 khóa; revenue 560; cost 370 | Chưa chạy |
| T02 | Xem CC01 rồi bỏ CC | CC01 37.5%; tổng công ty 33.9286%, không 62.5/31.25% | Chưa chạy |
| T03 | Distinct tại hai CC và công ty | 2, 2 và 3; không cộng thành 4 | Chưa chạy |
| T04 | U_AB mở hai công ty kỳ 011 | Hai nhóm USD/EUR; không có tổng tiền trộn | Chưa chạy |
| T05 | Hai CC cùng text Kinh doanh | Vẫn là hai thành viên A100/CC01 và A100/CC02 | Chưa chạy |
| T06 | Node N_BAC của H_MGMT/V2026 | Revenue 560; margin 33.9286%; distinct 3 | Chưa chạy |
| T07 | Đổi A100 từ kỳ 011 sang 012 | 2 dòng, 200/130 USD, margin 35%, distinct 2 | Chưa chạy |
| T08 | Chọn cả 011–012 theo hợp đồng | Revenue 760/cost 500; margin 34.2105%; distinct 3 | Chưa chạy |
| T09 | Tồn cuối 011, cuối 012 và cuối phạm vi | 190, 195 và 195 EA | Chưa chạy |
| T10 | Bỏ S04 trong ca thiếu dữ liệu | INCOMPLETE cho cuối 011; không tự dùng 80 hay tổng 120 | Chưa chạy |
| T11 | Dùng persona U_A đúng đường triển khai | Không thấy dòng hay tổng B200, kể cả qua chức năng xuất được phép kiểm | Chưa chạy |
| T12 | So U_A và U_AB | Khác phạm vi đúng thiết kế; không sửa quyền để làm tổng bằng | Chưa chạy |
| T13 | Mẫu số revenue 0 trong ca riêng, cost 10 | Margin không xác định, không 0%; profit -10 cùng currency | Chưa chạy |
| T14 | Ca S2 riêng: R02 revenue thành 320 | 580/370 USD; margin 36.2069%; trạng thái S2 rõ | Chưa chạy |
| T15 | Refresh thất bại khi còn S1 | Số cũ vẫn gắn S1/lần thành công cũ và cảnh báo lỗi | Chưa chạy |
| T16 | Kiểm lưu/chia sẻ/xuất theo chính sách đã duyệt | Không phân phối giá trị hoặc khóa ngoài đối tượng nhận được phép | Chưa chạy |

Thực hiện T11/T16 chỉ trong phạm vi được phê duyệt, với dữ liệu/đối tượng kiểm thử được phép. Nếu phát hiện quá phạm vi, dừng phân phối, giữ bằng chứng tối thiểu cần thiết và bàn giao cho quản trị viên; không tiếp tục thu thập thêm dữ liệu để “chứng minh” lỗi.

Đối chiếu tiền theo giá trị đầy đủ trong cùng currency trước khi xét định dạng. Fixture dùng tiền nguyên nên kỳ vọng chênh lệch tiền bằng 0. Margin đối chiếu công thức chính xác và quy tắc hiển thị bốn số lẻ của phần trăm; không sửa công thức để ép chuỗi hiển thị trùng. Với dữ liệu thực, độ chính xác và dung sai phải được chốt theo chỉ tiêu/tiền tệ trước khi quan sát lỗi.

## Lỗi thường gặp và cách sửa

| Lựa chọn/cách làm | Vì sao không đạt | Cách xử lý có thể kiểm chứng |
|---|---|---|
| Chọn công cụ vì đã kết nối thành công | Chỉ chứng minh đường truyền, chưa chứng minh ngữ nghĩa | Chạy bộ test tại lá, node, tổng và phạm vi người dùng |
| Gọi mọi workbook là Excel | Che khác biệt add-in, bảng phẳng, cache và công thức | Ghi đủ nguồn–client–mode–identity–bản sao |
| Chọn SUM hoặc AVERAGE cho margin vì có sẵn | Sai thứ tự tính tại subtotal | Mang tử/mẫu và tính tại cấp yêu cầu, hoặc hỏi lại nguồn |
| Cộng distinct của các CC | Không biết tập khách hàng giao nhau | Để nguồn tính đúng cấp hoặc có dữ liệu đủ và được phép |
| Chọn MAX tồn để tránh SUM ngày | MAX lượng không phải lượng tại ngày cuối | Áp dụng ngày chốt theo từng nhóm; test giảm tồn và thiếu snapshot |
| Bỏ currency vì mọi cột đều là số | Tổng USD/EUR nhìn hợp lý nhưng không có đơn vị | Tách currency hoặc dùng chỉ tiêu quy đổi có hợp đồng riêng |
| Dùng caption như khóa | Hai trung tâm cùng text bị gộp | Giữ khóa phạm vi và kiểm tra membership hierarchy |
| Dùng slicer thay cho quyền | Dữ liệu ngoài phạm vi vẫn có thể đã nằm ở đích | Thiết kế/kiểm quyền truy cập và lưu trữ; không coi lọc giao diện là bảo mật |
| Gắn nhãn live rồi bỏ kiểm refresh/lưu | Có thể còn số hoặc file của mốc cũ | Ghi mốc nguồn, lần thành công, trạng thái và nội dung bản sao |
| So nguồn U_AB với báo cáo U_A | Khác tập dữ liệu hợp lệ bị hiểu thành thiếu số | So cùng quyền/phạm vi được phép; giữ kiểm thử hai persona riêng |
| Bê kết luận BW sang Datasphere analytic model | Đổi loại đối tượng và đường tiêu thụ | Kiểm tài liệu đúng đối tượng rồi làm lại ma trận |
| Cho điểm giao diện cao để bù G2/G3 chưa đạt | Công cụ sai số/quá quyền vẫn bị chọn | Cổng bắt buộc trước, tiêu chí tiện dụng sau |

## Bài thực hành

Mỗi bài bắt đầu từ fixture S1 gốc, không cộng dồn biến thể. Không cần kết nối SAP để làm phần tính và lập luận.

### Bài 1. Sửa kết luận chọn Import

Một người đề xuất: “E1 đã có margin 37.5 và 25, nên dùng AVERAGE là được 31.25%; khách hàng là SUM 2+2=4. Chọn Power BI Import vì có sẵn hai cột.” Hãy chỉ ra phần nào có thể sửa bằng dữ kiện E1, phần nào E1 không đủ và kết luận nên viết lại thế nào.

### Bài 2. Đổi cấp và đổi kỳ

Tính revenue, cost, margin và distinct của A100 khi chọn cả 011–012. Nêu hai test sẽ phát hiện việc cộng lại các chỉ tiêu không cộng được. Không dùng dữ liệu B200 vào phép tính này.

### Bài 3. Cuối kỳ bị thiếu

Người thiết kế chọn MAX(QUANTITY) theo nhà máy trong kỳ 011 để tránh cộng cả ngày. Tính số họ nhận được và so với hợp đồng. Sau đó xét biến thể độc lập thiếu S04: có được lấy S02 cho P02 không?

### Bài 4. Cùng chữ, khác thành viên

Báo cáo chỉ tải cột `CC_TEXT`, revenue và cost. Người dùng thấy một hàng “Kinh doanh” có 560/370 USD và nói hierarchy đã đúng. Hãy giải thích điều gì đã biết, điều gì chưa biết và cần yêu cầu thêm những trường/bằng chứng nào. Không suy rằng 560 sai chỉ vì hai lá bị gộp.

### Bài 5. Quyền và dữ liệu đã nhập

Bản nguồn cho U_A chỉ có A100. Một bản Import được refresh bằng danh tính có phạm vi A100+B200 rồi đặt slicer mặc định A100. Có đủ điều kiện phát cho U_A chưa? Nêu hành động an toàn và bằng chứng cần có, không hướng dẫn tự thay quyền.

### Bài 6. Chọn đường cho nguồn khác

Một nhóm khác chỉ có SAP Datasphere analytic model và muốn dùng Excel. Họ dẫn quyết định A trong case BW để chọn Analysis for Microsoft Office. Viết lại quyết định sơ bộ, nêu tài liệu phải kiểm và ba test ngữ nghĩa tối thiểu; chưa được đánh dấu runtime PASS.

### Đáp án gợi ý bài thực hành

<details>
<summary>Mở lời giải và lý do cho Bài 1–6</summary>

### Bài 1

E1 còn revenue/cost nên có thể sửa margin thành `(400+160-250-120)/(400+160)=190/560=33.9286%`. Không dùng AVERAGE hay SUM cột tỷ lệ. Hai số distinct 2/2 không chứa phần giao C02, nên không đủ tính ra 3; cần kết quả nguồn đúng cấp hoặc dữ liệu/mô hình đủ và được phép. Kết luận đúng là “Import E1 có thể đáp ứng margin sau thiết kế đúng; chưa đáp ứng distinct công ty và toàn bộ sản phẩm”. Chưa có căn cứ phát hành như báo cáo tương đương.

### Bài 2

A100 hai kỳ có revenue 760, cost 500, profit 260, margin 34.2105% và distinct 3 trên 7 dòng. Test bỏ chiều kỳ phải trả `260/760`, không trung bình của 33.9286% và 35%. Test distinct hai kỳ phải đếm hợp `{C01,C02,C03}` thay vì cộng 3+2. Cùng nguồn, currency và quyền vẫn phải giữ nguyên khi đổi mức xem.

### Bài 3

MAX theo nhà máy cho P01 = 120 và P02 = 80, tổng 200 EA; sai với số cuối 011 là 120+70=190 EA. Nguyên nhân là P02 giảm tồn, nên giá trị lớn nhất không nằm ở ngày chốt. Khi thiếu S04, hợp đồng yêu cầu INCOMPLETE chứ không lùi ngày tự động. Nếu nghiệp vụ muốn fallback, đó là một hợp đồng mới cần phê duyệt và test riêng; không âm thầm đổi để có số.

### Bài 4

560/370 khớp tổng công ty trong cùng điều kiện, nhưng không chứng minh hai trung tâm và hierarchy còn giữ được. Cần `(COMPANY,CC)`, text riêng, hierarchy ID/version/reference date theo yêu cầu, node/membership và loại dòng nếu có tổng. Test phải mở ra được hai lá với margin 37.5%/25%, rồi đóng lại node cho margin 33.9286% và distinct 3. Tổng đúng không phục hồi được thông tin đã bỏ khỏi bản xuất.

### Bài 5

Chưa đủ. Slicer mặc định chỉ là trạng thái trình bày, không chứng minh dữ liệu B200 đã bị ngăn đối với U_A ở bản sao. Không phân phối bản hiện tại trước khi người có trách nhiệm xác nhận cơ chế quyền/lưu/xuất và test phạm vi người nhận. Có thể xem xét bản chỉ chứa dữ liệu được phép hoặc cơ chế phân quyền đích đã duyệt, nhưng không tự thực hiện thay quyền. Giữ đối chiếu nguồn và đích theo danh tính hiệu lực và kiểm chứng không thấy dòng/tổng ngoài phạm vi.

### Bài 6

Không áp dụng kết luận BW nguyên xi. Đối chiếu tài liệu Datasphere **Consume Data in Microsoft Excel via an SAP Add-In** và yêu cầu hệ thống hiện hành của **SAP Analytics Cloud, add-in for Microsoft Excel** cho đúng kiểu analytic model, kết nối và môi trường. Dự kiến thử đường được hỗ trợ qua SAC, chưa kết luận triển khai đạt. Ba test tối thiểu có thể là calculated measure tại tổng, hierarchy/biến/ngày tham chiếu và hai persona đúng phạm vi; thêm currency/exception aggregation nếu thuộc hợp đồng của model. Không tự đọc view quan hệ thay thế rồi gọi là cùng analytic model.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao ghi tên nguồn và tên công cụ vẫn chưa đủ để kết luận một báo cáo kế thừa ngữ nghĩa SAP?
2. Một chỉ tiêu có thể đúng ở mọi dòng lá nhưng sai ở subtotal trong trường hợp nào?
3. Vì sao việc không đủ thông tin để tái dựng khác với một công thức được viết sai dù có đủ đầu vào?
4. Khi nào một tổng tiền khớp vẫn chưa chứng minh hierarchy và danh tính thành viên còn nguyên?
5. DirectQuery hoặc nhãn live có tự bảo đảm số đang hiển thị là dữ liệu mới nhất và mỗi người dùng áp dụng đúng quyền nguồn không?
6. Vì sao phải tách trạng thái không xác định hoặc chưa đầy đủ khỏi giá trị số 0 trong hợp đồng báo cáo?
7. Một quyết định ưu tiên PoC khác một biên bản nghiệm thu sản xuất ở những bằng chứng nào?

<details>
<summary>Mở gợi ý trả lời câu hỏi 1–7</summary>

1. Còn phải xác định loại đối tượng, connector/mode, nơi tính, danh tính hiệu lực, bản sao và phiên bản. Cùng công cụ có thể đọc query đã quản trị hoặc tập phẳng thiếu quy tắc; tên gọi không mô tả đường thực thi.
2. Khi client cộng hoặc lấy trung bình các tỷ lệ lá, cộng distinct có phần giao, hay cộng snapshot qua ngày. Subtotal phải tính theo quy tắc của measure tại đúng phạm vi, không theo hình thức cột số.
3. Công thức margin sai trên E1 có thể sửa vì còn tử/mẫu. Distinct công ty không suy ra duy nhất từ hai số distinct nhóm khi không biết phần giao; đổi hàm cộng không tạo lại thông tin đã mất. Cần thay sản phẩm hoặc nguồn tính trong phạm vi được phép.
4. Khi caption gộp các khóa khác nhau, membership chưa được kiểm hoặc cả node và lá cùng được đưa vào tổng. Khớp tổng công ty chỉ là một phép kiểm; cần khóa, cấu trúc và kết quả qua nhiều cấp để chứng minh hierarchy.
5. Không. Phải kiểm lần truy vấn/refresh thành công, snapshot, cache và danh tính đi tới nguồn theo cấu hình thực tế. Tài khoản đăng nhập giao diện và một nhãn mode chưa chứng minh điều đó; bản sao/giá trị lưu còn có chính sách riêng.
6. Số 0 là một giá trị xác định, còn mẫu số 0 làm tỷ lệ không xác định và thiếu snapshot làm số tồn chưa đủ. Đổi mọi trạng thái thành 0 có thể tạo quyết định nghiệp vụ sai và che mất điều kiện phải dừng công bố.
7. Ưu tiên PoC dựa vào yêu cầu, tài liệu hỗ trợ và kế hoạch test. Nghiệm thu còn cần observed/runtime cho đúng cấu hình, phạm vi người dùng, dữ liệu lưu/xuất, mốc dữ liệu và các cổng bắt buộc đã được xác nhận; không chép expected thành PASS.

</details>

## Checklist nghiệm thu

- [ ] Hồ sơ ghi đúng đối tượng nguồn, phiên bản, client/add-in, connector/mode và đường triển khai đang xét.
- [ ] Từng measure có quy tắc tại lá, subtotal/tổng và nơi chịu trách nhiệm tính; phần giữ/tái dựng/loại/chưa chứng minh được tách rõ.
- [ ] A100/011/USD/S1 khớp 5 khóa và 560/370 USD; không trộn R06/B200/EUR hoặc R07–R08/kỳ 012.
- [ ] Margin tại công ty là 190/560; không SUM hay AVERAGE hai tỷ lệ trung tâm, không nhân 100 hai lần khi định dạng.
- [ ] Distinct công ty là 3; thiết kế không suy từ 2+2, và dữ liệu cần để tính chỉ nằm trong phạm vi được phép.
- [ ] Cuối kỳ 011/012 và cuối phạm vi lần lượt là 190/195/195 EA; ca thiếu S04 giữ INCOMPLETE, không fallback im lặng.
- [ ] Khóa công ty/trung tâm, caption, hierarchy/version/ngày tham chiếu và membership được đối chiếu; không cộng cả node lẫn lá.
- [ ] Đổi kỳ, mẫu số 0 và tiền tệ khác có kết quả lẫn trạng thái đúng hợp đồng, không chỉ thay nhãn giao diện.
- [ ] Danh tính hiệu lực, U_A/U_AB và đường desktop/dịch vụ đã xét riêng; không dùng slicer hoặc tài khoản rộng hơn để thay bằng chứng quyền.
- [ ] Snapshot, lần refresh thành công, cache và lỗi được ghi đúng; S1 còn cũ không bị đổi nhãn thành S2 mới.
- [ ] Nội dung lưu/chia sẻ/xuất của workbook hoặc model nằm trong chính sách đã duyệt; ngoại lệ quá phạm vi được chuyển đúng đầu mối và chưa phân phối.
- [ ] G1–G5 có expected/observed và người chịu trách nhiệm; mục chưa chạy vẫn ghi chưa chạy, không gọi quyết định PoC là nghiệm thu sản xuất.

## Tổng kết

Một quyết định tốt phải chỉ ra đường tiêu thụ nào giữ quy tắc ở nguồn, quy tắc nào phải dựng lại và phần nào chưa chứng minh được. Tỷ lệ cần tử/mẫu đúng cấp, distinct cần tập hợp đủ thông tin, tồn cần thời điểm đúng theo nhóm, còn quyền cần đi theo danh tính và bản sao thực tế.

Đối với case BW, ta ưu tiên **thử** workbook Analysis for Microsoft Office vì phù hợp query đã quản trị và nhu cầu kiểm soát trong Excel; loại phương án Import E1 ở phạm vi đầy đủ vì thiếu thông tin; giữ DirectQuery làm ứng viên phải kiểm chứng. Kết luận này là lựa chọn có điều kiện của tình huống, không phải xếp hạng phổ quát Excel, SAP và Power BI.

Trước khi đưa một báo cáo vào sử dụng, người bàn giao cần một bộ hồ sơ gồm hợp đồng ngữ nghĩa, metadata đường tiêu thụ, bảng expected/observed, phạm vi quyền, mốc dữ liệu, ngoại lệ và quyết định nghiệm thu. Nếu chỉ có ảnh chụp vài ô trùng nhau, công việc kiểm chứng vẫn chưa hoàn tất.

## Tài liệu tham khảo

Các nguồn dưới đây là tài liệu chính thức được tra cứu cho bài. Điều kiện hỗ trợ thay đổi theo nguồn, connector, phiên bản add-in, nền tảng client và chế độ triển khai; luôn kiểm tra lại bộ tài liệu áp dụng cho hệ thống cụ thể. Fixture, phép tính và cổng nghiệm thu trong bài do tình huống học tập quy định, không phải biên bản sản phẩm đã chạy.

1. [SAP Learning: Presenting Analytics](https://learning.sap.com/courses/getting-started-building-an-on-premise-data-warehouse-using-sap-bw-4hana/presenting-analytics_f8fbddf3-e23e-436f-b5e6-3e4f3fb51b9b): vị trí của workbook Analysis for Microsoft Office khi tiêu thụ BW Query.
2. [SAP Learning: Selecting the Right Add-in for Microsoft Office](https://learning.sap.com/courses/creating-workbooks-using-the-sap-analytics-cloud-add-in-for-microsoft-excel/selecting-the-right-add-in-for-microsoft-office_a17168d8-ff86-45ce-beac-639ffe5dd1d7): phân biệt các add-in SAP trong Office, không dùng tên gọi chung thay cho loại sản phẩm.
3. [SAP Learning: Working with Analytic Models](https://learning.sap.com/courses/exploring-sap-datasphere-1/working-with-analytic-models_c7cf24f2-5b59-4fe4-b992-08dc0376f294): khả năng ngữ nghĩa của Datasphere analytic model.
4. [SAP Help: Consume Data in Microsoft Excel via an SAP Add-In](https://help.sap.com/docs/SAP_DATASPHERE/43509d67b8b84e66a30851e832f66911/ef6e226fc32e48a5b3655fdb1102c0d5.html): đường tiêu thụ analytic model và phân biệt add-in; kiểm tra đúng phiên bản tài liệu.
5. [Microsoft Learn: Import vs. DirectQuery for SAP BW](https://learn.microsoft.com/en-us/power-query/connectors/sap-bw/import-vs-directquery): nơi xử lý truy vấn/cache và rủi ro tổng hợp thêm trên dữ liệu nhập.
6. [Microsoft Learn: Implementation details](https://learn.microsoft.com/en-us/power-query/connectors/sap-bw/implementation-details): các khác biệt/giới hạn của SAP BW connector, không suy rằng MDX có hành vi giống mọi công cụ SAP.
7. [Microsoft Learn: Navigate the query objects](https://learn.microsoft.com/en-us/power-query/connectors/sap-bw/navigate-query-objects): đối tượng, mức chọn dữ liệu và tham số query trong quy trình Power Query tương ứng.
8. [Microsoft Learn: Overview of single sign-on for on-premises data gateways](https://learn.microsoft.com/en-us/power-bi/connect-data/service-gateway-sso-overview): danh tính tương tác và refresh qua gateway, cần kiểm chứng theo nguồn được hỗ trợ.
9. [SAP Help: System Requirements and Technical Prerequisites](https://help.sap.com/docs/r/2b73edbc8f8f4189a36bc7a2e038185c/cloud/en-US/ddbdfe77a32c424ba4bc98704e9ba3f3.html): tra điều kiện hiện hành cho SAP Analytics Cloud, add-in for Microsoft Excel, không suy từ tài liệu hoặc cấu hình cũ.
