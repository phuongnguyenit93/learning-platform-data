# Nghiệm thu cùng một chỉ tiêu trên SAP, Excel và công cụ BI

> **Trọng tâm bài học:** Nghiệm thu cùng một chỉ tiêu tại ba điểm SAP, Excel và BI bằng bộ chứng từ, ngữ cảnh và mức bảo đảm đã chốt. **Nguyên tắc cốt lõi:** So từng điểm với kỳ vọng độc lập, kiểm khóa và đơn vị trước tổng tiền, rồi chỉ kết luận trong phạm vi có bằng chứng; ba ô tổng giống nhau không thay phép kiểm đó.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Viết hợp đồng chỉ tiêu và xác định mức nghiệm thu dòng, nhóm hoặc đường dịch vụ cần chứng minh.
2. Tính oracle độc lập cho hai persona từ fixture, giữ đúng khóa chứng từ, dấu và từng currency.
3. Lập manifest riêng cho SAP, Excel và BI, kiểm danh tính hiệu lực, checkpoint, biến và grain trước khi so số.
4. Phát hiện thiếu/thừa/trùng khóa, sai thuộc tính, amount thiếu và sai lệch bù trừ dù các tổng khớp.
5. Áp dụng dung sai đã chốt tại đúng cấp và phân biệt lỗi giá trị với khác định dạng hoặc khác ngữ cảnh.
6. Lập hồ sơ chênh lệch, tiêu chí chấp nhận và kết luận có giới hạn, tách mô phỏng khỏi runtime chưa thực hiện.

Một báo cáo SAP, một workbook Excel và một trang BI cùng hiển thị **1.400 EUR** chưa đủ để kết luận chúng đúng. Cả ba có thể cùng bỏ một chứng từ bằng không, cùng đọc một bản dữ liệu cũ hoặc cùng kế thừa một lỗi lọc. Mục tiêu nghiệm thu là chứng minh ba kết quả trả lời **cùng một câu hỏi nghiệp vụ**, trên đúng tập chứng từ được phép, chứ không chỉ làm cho ba ô tổng giống nhau.

Bài này thuộc chương **Excel và BI ngoài SAP** của **SAP Data Analytics**. Trọng tâm là gói bằng chứng đầu-cuối: từ hợp đồng chỉ tiêu và nguồn tham chiếu độc lập tới kết quả SAP, Excel, BI, danh sách ngoại lệ và quyết định nghiệm thu có giới hạn. Bài không chọn lại connector, không triển khai một pipeline và không coi thao tác bấm Refresh là bằng chứng dữ liệu đã đúng.

> **Phạm vi thực hành:** Tất cả mã công ty, chứng từ, danh tính, ảnh chụp và quan sát trong bài là dữ liệu tổng hợp. Mã JavaScript chỉ tính trên các hằng số trong bộ nhớ, không kết nối mạng hay đọc hệ thống SAP. Các kết quả mang nhãn “quan sát giả lập” không phải log chạy SAP, Excel hoặc Power BI thật. Không cần tài khoản, mật khẩu, token, thao tác ghi nguồn, thay quyền hay phát hành báo cáo để học bài này.

## 1. Bối cảnh và đối tượng được nghiệm thu

### 1.1. Không nghiệm thu một cái tên chung chung

“Doanh thu”, “net sales” và “giá trị thuần” có thể được ba nhóm hiểu theo ba cách. Nếu một bên lấy tiền hóa đơn, một bên lấy doanh thu đã ghi nhận, còn một bên cộng tiền gồm thuế, việc chỉnh công thức cho ba tổng khớp sẽ làm mất dấu vấn đề thật.

Trong bài, chỉ tiêu có mã học tập **NET_DOC_V1 — giá trị thuần chứng từ đã ghi nhận trong lát kiểm soát**. Đây là tổng số tiền có dấu của các dòng đủ điều kiện; số tiền đã được fixture quy định là không gồm thuế. Không tính lại từ đơn giá, không quy đổi tiền và không tự diễn giải chỉ tiêu này thành doanh thu kế toán theo một chuẩn ghi nhận nào. Trên hệ thống thật, chủ nghiệp vụ phải xác nhận riêng tên trường, ý nghĩa dấu và đối tượng nguồn được hỗ trợ.

Một đối tượng nghiệm thu đầy đủ gồm:

- Định nghĩa nghiệp vụ và phiên bản chỉ tiêu.
- Tập nguồn tham chiếu đã được phê duyệt, không chỉ một ảnh chụp màn hình SAP.
- Ba đường đọc cụ thể, mỗi đường có đối tượng, phiên bản, chế độ và danh tính hiệu lực.
- Grain đầu vào, grain đầu ra và khóa dùng để so.
- Các điều kiện công ty, năm/kỳ, trạng thái, tiền tệ và mốc dữ liệu.
- Cổng dữ liệu, cổng quyền và cổng bằng chứng, cùng điều kiện chấp nhận từng cổng.

Đổi một trong các yếu tố trên có thể tạo một phép thử khác. Chẳng hạn, đối chiếu Power BI Desktop hôm nay với workbook đã lưu hôm qua không phải bằng chứng rằng một connector làm sai số tiền.

### 1.2. Ba bên khớp nhau khác với ba bên khớp nguồn chuẩn

Ký hiệu **O** là kết quả kỳ vọng từ hợp đồng và fixture; **S**, **E**, **B** lần lượt là kết quả SAP, Excel và BI. Điều cần chứng minh trong phạm vi bài là `S = O`, `E = O`, `B = O`, tại từng mức đã cam kết. Kiểm thêm `S = E = B` giúp trình bày, nhưng không thay ba phép so với O.

Ví dụ, nếu người kiểm thử xuất một bảng SAP đã sai, dùng chính bảng đó làm đầu vào Excel rồi nạp tiếp vào BI, ba kết quả sẽ khớp theo thiết kế. Điều đó chỉ chứng minh một chuỗi sao chép nhất quán, chưa chứng minh chỉ tiêu đúng với chứng từ.

**Độc lập** không bắt buộc phải dùng ba hệ quản trị khác nhau. Nó đòi hỏi dữ kiện kỳ vọng và quy tắc đối chiếu không được sinh đơn thuần bằng cách sao chép đầu ra đang bị kiểm tra. Với fixture nhỏ, một người tính từ bảng chứng từ và một chương trình tham chiếu minh bạch đủ giúp phát hiện lỗi chung. Với dữ liệu thật, cần nguồn kiểm soát được chủ dữ liệu xác nhận và mức bằng chứng phù hợp; không tự đọc bảng nội bộ hay mở rộng quyền để tạo “oracle”.

### 1.3. Nghiệm thu đúng ở mức nào phải nói ở mức đó

| Mức bảo đảm | Có thể kết luận khi đạt | Không được suy rộng |
|---|---|---|
| Nhãn/định dạng | Tiền tệ, dấu và số lẻ hiển thị theo thiết kế | Giá trị nền, tập dòng hoặc quyền đã đúng |
| Tổng nhóm | Giá trị theo khóa nhóm đã chốt khớp O | Mọi chứng từ trong nhóm đều đúng |
| Chi tiết dòng | Tập khóa, số lần xuất hiện, thuộc tính và amount của các dòng được so khớp | Mọi dữ liệu ngoài lát kiểm thử hoặc mọi đường gọi đều đúng |
| Hai phạm vi người dùng | Từng phạm vi thử có đúng tập dữ liệu mong đợi | Bản xuất, cache và mọi người nhận khác đều an toàn |
| Đường dịch vụ | Đúng cấu hình, danh tính, bản dữ liệu và lượt chạy dịch vụ đã thử | Mọi lần refresh tương lai hay mọi môi trường đều được bảo đảm |

Nếu đầu ra SAP là bảng tổng hợp hai dòng, không được so số dòng hiển thị ấy với bảy dòng chứng từ rồi báo mất năm dòng. Hãy so khóa nhóm và số kiểm soát tại mức tổng hợp. Muốn kết luận ở mức dòng cần một đầu ra chi tiết hoặc lớp bằng chứng truy vết được phê duyệt; thiếu phần đó phải ghi giới hạn thay vì tự tái tạo chi tiết không có thật.

## 2. Chốt hợp đồng và ngữ cảnh trước khi lấy số

### 2.1. Hợp đồng NET_DOC_V1

| Thành phần | Quy định của bài | Điều cần giữ nguyên khi so |
|---|---|---|
| Nguồn/client | `ERP_A` / `100` | Không trộn hệ thống hoặc client có cùng mã chứng từ |
| Ảnh chụp | `S1` | Mỗi dòng của lượt chính thuộc cùng một phiên bản dữ liệu |
| Năm/kỳ tài chính | `2026` / `011` | Không lấy “tháng 11” thay mã kỳ khi chưa có ánh xạ |
| Trạng thái | `POSTED` | `DRAFT` không thuộc chỉ tiêu |
| Phạm vi hẹp | Persona `U_A`, chỉ công ty `A100` | Phạm vi đã được phê duyệt, không phải filter bảo mật tự đặt |
| Phạm vi rộng | Persona `U_AB`, công ty `A100` và `B200` | Là lượt kiểm riêng, không dùng số rộng làm chuẩn cho lượt hẹp |
| Đơn vị tiền | Tiền giao dịch, giữ `CURRENCY` | Không cộng EUR với USD, không gán nhãn thay phép chuyển đổi |
| Giá trị dòng | `AMOUNT_TXN`, đã có dấu, hai chữ số thập phân trong fixture | Không đổi dấu lần nữa, không lấy trị tuyệt đối trước tổng |
| Khóa dòng | `SOURCE, CLIENT, COMPANY, FY, DOC, ITEM` | Mỗi khóa có đúng một dòng trong một snapshot |
| Thuộc tính so riêng | `SNAP, PERIOD, STATE, CURRENCY` và amount | Không thêm thuộc tính bị sai vào khóa để né phát hiện |
| Khóa chứng từ | Bỏ `ITEM` khỏi khóa dòng | Không đếm riêng `DOC` khi khác công ty hoặc năm |
| Khóa nhóm | `COMPANY, FY, PERIOD, CURRENCY` trong phạm vi S1/ERP_A/100 đã cố định | Tổng nhóm không làm mất dấu currency hoặc công ty |
| NULL | Thiếu amount ở dòng thuộc phạm vi là lỗi tính đầy đủ | Không thay bằng 0 và báo tổng hoàn chỉnh |
| Dung sai | Khóa, bộ đếm, thuộc tính và tiền theo cent phải khớp chính xác | Không nới ngưỡng sau khi nhìn thấy chênh lệch |

Khóa này là **hợp đồng của dữ liệu học tập**, không phải tuyên bố rằng mọi CDS view, BW Query, calculation view hay bảng kế toán SAP đều có cùng khóa. Khi đổi nguồn, phải xác nhận grain và khóa bằng tài liệu nguồn trước.

### 2.2. Tách bộ lọc nghiệp vụ khỏi danh tính thực thi

Một người mở Power BI bằng tài khoản A không có nghĩa nguồn SAP đang thực thi truy vấn bằng A. Với mô hình nhập dữ liệu, người xem có thể đọc bản sao được nạp trước đó; với một đường DirectQuery qua gateway, danh tính còn phụ thuộc cấu hình xác thực. Không suy điều đó chỉ từ tên người mở trang hoặc từ việc có nút SSO.

Tài liệu [Microsoft về SSO qua gateway](https://learn.microsoft.com/en-us/power-bi/connect-data/service-gateway-sso-overview) phân biệt danh tính truy vấn tương tác với danh tính dùng cho refresh trong những cấu hình được hỗ trợ. Vì vậy, hồ sơ nghiệm thu phải ghi bằng chứng danh tính cho **đúng đường đọc**; không lấy kết quả Desktop thay kết quả dịch vụ. Bài chỉ kiểm chính sách được cấp sẵn, không hướng dẫn cấu hình hay cấp quyền.

| Điểm đọc | Danh tính người thao tác | Danh tính đọc nguồn/bản sao cần xác minh | Bằng chứng cần có |
|---|---|---|---|
| SAP | Người mở báo cáo hoặc chạy truy vấn được duyệt | Phiên thực thi của đúng đối tượng nguồn | Tham chiếu lượt chạy và xác nhận phạm vi được phép |
| Excel | Người mở workbook | Kết nối của từng data source, không chỉ người mở file | Data source được chọn, prompt, snapshot và bằng chứng nguồn phù hợp |
| BI Desktop | Người thiết kế hoặc tester | Danh tính kết nối và bản dữ liệu đang dùng | Mode, lần tải, phạm vi và object/version |
| BI service | Người xem/danh tính refresh theo thiết kế | Danh tính thực của đường tương tác hoặc nạp | Cấu hình được quản trị viên xác nhận và lượt thử riêng |

Chỉ điền loại danh tính, tên thử giả lập và mã bằng chứng vào biên bản. Không sao chép mật khẩu, token, connection string chứa bí mật hoặc toàn bộ log có dữ liệu nhạy cảm. Nếu quan sát được dữ liệu ngoài phạm vi, dừng đọc thêm, giữ bằng chứng tối thiểu và chuyển đúng người phụ trách.

### 2.3. Đóng băng nguồn, không chỉ đóng băng giờ chụp màn hình

Ba màn hình chụp cùng 10:00 vẫn có thể dùng ba lần tải khác nhau. Hợp đồng bài dùng snapshot S1 để tránh trộn thời điểm, không dùng đồng hồ làm bằng chứng thay nội dung.

Trong trường hợp nguồn không có snapshot truy vấn được, cần một cửa sổ dữ liệu bất biến hoặc checkpoint được chủ hệ thống xác nhận. Nếu dữ liệu vẫn đổi và không có cách ràng buộc mốc, lượt so là **chưa đủ điều kiện**, không phải “chênh trong dung sai vì hệ thống chạy liên tục”.

Theo [SAP Learning về refresh bảng Excel](https://learning.sap.com/courses/creating-workbooks-using-the-sap-analytics-cloud-add-in-for-microsoft-excel/refreshing-your-table_a1c5344d-6674-4392-a56e-80381e54135d), workbook có thể mở ra với dữ liệu lúc lưu; refresh model live và model nhập đọc các mốc khác nhau. Từ đó, trong hồ sơ này cần ghi cả mốc nguồn đã xác nhận lẫn lần lấy dữ liệu thành công, không chỉ thời điểm bấm refresh. Đây là yêu cầu kiểm soát của bài, không phải cam kết mỗi công cụ đều cung cấp một trường snapshot sẵn có.

## 3. Sản phẩm mẫu: một gói nghiệm thu ba điểm tiêu thụ

### 3.1. Câu hỏi và phạm vi bàn giao

Nhóm dữ liệu chuẩn bị báo cáo NET_DOC_V1 cho kỳ 011/2026. SAP là một điểm tiêu thụ của nguồn mô hình được duyệt; Excel và BI là hai điểm khác. Cần chứng minh số theo từng công ty/tiền tệ và khả năng truy vết về dòng chứng từ, trước khi chủ nghiệp vụ xem xét bàn giao.

Đường kỹ thuật cụ thể phải được ghi trong hồ sơ triển khai: object/version, giao diện, client/add-in hoặc connector, mode và nơi chạy. Các nhãn **SAP**, **Excel**, **BI** trong fixture chỉ là ba đầu ra mô phỏng, không khẳng định một nguồn thực tế hỗ trợ đồng thời mọi đường kết nối. Bài không yêu cầu đổi sang bảng bên dưới nếu một giao diện không cung cấp chi tiết cần thiết.

Sản phẩm của case gồm:

1. Hợp đồng NET_DOC_V1 và hai persona đã chốt.
2. Fixture S1, số kỳ vọng độc lập và quy tắc so.
3. Ba manifest lượt chạy, ba đầu ra chi tiết hoặc bằng chứng chi tiết tương ứng.
4. Bảng nhóm kiểm soát, danh sách chênh lệch và ma trận ca thử.
5. Biên bản tách rõ đạt trên mô phỏng, chưa chạy runtime và phần chưa thể nghiệm thu.

### 3.2. Fixture S1 tự chứa

Mỗi dòng dưới đây là một dòng chứng từ giả lập. `RID` chỉ là mã tham chiếu trong bài; khóa so vẫn là sáu cột đã nêu. Tất cả dòng có `SNAP=S1`, riêng nguồn/client/năm/kỳ/trạng thái được ghi rõ để kiểm các điều kiện loại trừ. Dấu chấm trong cột số là dấu thập phân; không dùng dấu phân nhóm hàng nghìn trong dữ liệu máy.

| RID | SOURCE | CLIENT | COMPANY | FY | PERIOD | DOC | ITEM | STATE | CURRENCY | AMOUNT_TXN |
|---|---|---|---|---|---|---|---|---|---|---:|
| R01 | ERP_A | 100 | A100 | 2026 | 011 | D001 | 010 | POSTED | EUR | 1000.00 |
| R02 | ERP_A | 100 | A100 | 2026 | 011 | D001 | 020 | POSTED | EUR | 250.00 |
| R03 | ERP_A | 100 | A100 | 2026 | 011 | D002 | 010 | POSTED | EUR | -100.00 |
| R04 | ERP_A | 100 | A100 | 2026 | 011 | D003 | 010 | POSTED | EUR | 0.00 |
| R05 | ERP_A | 100 | A100 | 2026 | 011 | D004 | 010 | POSTED | EUR | 250.00 |
| R06 | ERP_A | 100 | A100 | 2026 | 011 | D005 | 010 | POSTED | USD | 80.00 |
| R07 | ERP_A | 100 | A100 | 2026 | 011 | D006 | 010 | POSTED | USD | -20.00 |
| R08 | ERP_A | 100 | B200 | 2026 | 011 | D001 | 010 | POSTED | EUR | 700.00 |
| R09 | ERP_A | 100 | B200 | 2026 | 011 | D007 | 010 | POSTED | EUR | -50.00 |
| R10 | ERP_A | 100 | A100 | 2026 | 012 | D008 | 010 | POSTED | EUR | 300.00 |
| R11 | ERP_A | 100 | A100 | 2025 | 011 | D009 | 010 | POSTED | EUR | 400.00 |
| R12 | ERP_A | 100 | A100 | 2026 | 011 | D010 | 010 | DRAFT | EUR | 500.00 |
| R13 | ERP_A | 200 | A100 | 2026 | 011 | D011 | 010 | POSTED | EUR | 600.00 |
| R14 | ERP_B | 100 | A100 | 2026 | 011 | D012 | 010 | POSTED | EUR | 900.00 |
| R15 | ERP_A | 100 | A100 | 2026 | 010 | D013 | 010 | POSTED | EUR | NULL |
| R16 | ERP_A | 100 | B200 | 2026 | 011 | D014 | 010 | POSTED | USD | 50.00 |

R15 không thuộc kỳ chính, nên amount thiếu của nó không làm nhóm kỳ 011 thành thiếu. Tuy nhiên, nếu đổi hợp đồng sang kỳ 010, phải ghi nhận thiếu amount; không được kế thừa kết luận đầy đủ của kỳ 011. Đây là ví dụ vì sao chất lượng một chỉ tiêu luôn gắn với phạm vi.

R08 cố ý trùng `DOC/ITEM` với R01 nhưng khác công ty. R02 và R05 cố ý cùng amount nhưng khác khóa. Hai đặc điểm này giúp phát hiện cách đếm/khử trùng sai mà một bộ dữ liệu toàn mã và tiền duy nhất sẽ không bộc lộ.

### 3.3. Kết quả chuẩn theo từng persona

Với **U_A**, giữ đúng R01–R07: bảy dòng và sáu chứng từ. Không cộng R08/R09/R16 của B200. Với **U_AB**, giữ R01–R09 và R16: mười dòng và chín chứng từ. R10–R15 đều không thuộc hợp đồng chính vì các lý do trong bảng.

| Persona | COMPANY | FY/PERIOD | CURRENCY | Dòng | Chứng từ | Tổng dương | Tổng âm | Net | Tổng trị tuyệt đối |
|---|---|---|---|---:|---:|---:|---:|---:|---:|
| U_A | A100 | 2026/011 | EUR | 5 | 4 | 1500.00 | -100.00 | 1400.00 | 1600.00 |
| U_A | A100 | 2026/011 | USD | 2 | 2 | 80.00 | -20.00 | 60.00 | 100.00 |
| U_AB | A100 | 2026/011 | EUR | 5 | 4 | 1500.00 | -100.00 | 1400.00 | 1600.00 |
| U_AB | A100 | 2026/011 | USD | 2 | 2 | 80.00 | -20.00 | 60.00 | 100.00 |
| U_AB | B200 | 2026/011 | EUR | 2 | 2 | 700.00 | -50.00 | 650.00 | 750.00 |
| U_AB | B200 | 2026/011 | USD | 1 | 1 | 50.00 | 0.00 | 50.00 | 50.00 |

Phép tính U_A/EUR là `1000 + 250 - 100 + 0 + 250 = 1400`. Cần giữ cả hai khoản 250 của D001/020 và D004/010. D003/010 bằng không vẫn là một chứng từ hợp lệ; bỏ nó sẽ không đổi net nhưng làm sai độ phủ.

Trong riêng fixture này, mỗi chứng từ thuộc một currency, nên có thể kiểm lại tổng số chứng từ qua các nhóm tiền. Không biến điều kiện ngẫu nhiên đó thành quy tắc chung cho mọi nguồn. Khi một chứng từ có nhiều currency hoặc thuộc nhiều nhóm phân tích, đếm distinct ở tổng phải theo tập khóa đầy đủ, không cộng mù bộ đếm nhóm.

Không tạo một grand total `1460` cho U_A rồi gắn nhãn EUR. U_A có **1400 EUR và 60 USD**. Nếu cần một đồng báo cáo chung, đó là phiên bản chỉ tiêu khác với loại tỷ giá, ngày, nguồn tỷ giá, grain chuyển đổi và cách làm tròn riêng; không thêm trong lượt nghiệm thu này.

### 3.4. Luồng kiểm và ba quyết định thiết kế

```mermaid
flowchart TD
    C["Chốt hợp đồng NET_DOC_V1 và persona"] --> O["Tính kỳ vọng độc lập từ fixture S1"]
    C --> S["Lấy đầu ra SAP đúng ngữ cảnh"]
    C --> E["Lấy đầu ra Excel đúng ngữ cảnh"]
    C --> B["Lấy đầu ra BI đúng ngữ cảnh"]
    S --> M["Kiểm manifest và danh tính từng đường"]
    E --> M
    B --> M
    M --> G{"Cùng đối tượng, phạm vi và snapshot?"}
    G -->|Không| X["Chưa so số; giữ ngoại lệ ngữ cảnh"]
    G -->|Có| K["Kiểm khóa, số lần xuất hiện và giá trị dòng"]
    O --> K
    K --> T["So nhóm, currency và drill-down"]
    T --> D{"Đủ bằng chứng theo mức cam kết?"}
    D -->|Không| X
    D -->|Có| A["Ghi kết luận có giới hạn và điều kiện kiểm lại"]
```

- **Quyết định 1: O tách khỏi ba đầu ra.** Nếu một mapping làm cả ba bên đọc nhầm kỳ, phép so với fixture vẫn bắt được. Không lấy file xuất từ SAP làm chuẩn duy nhất cho chính SAP và hai bên còn lại.
- **Quyết định 2: So chi tiết trước khi tin tổng.** Các ca mất R04, sai bù trừ R02/R05 và đổi currency chứng minh một tổng khớp không xác nhận tập dữ liệu. Khi nguồn chỉ cho tổng hợp, hạ mức kết luận hoặc bổ sung lớp bằng chứng được phép, không bịa một bảng chi tiết.
- **Quyết định 3: Persona và snapshot là cổng trước phép cộng.** Một bảng đủ mười dòng của U_AB không thể được lọc lại sau khi thu bằng tài khoản rộng rồi dùng làm bằng chứng rằng U_A chỉ truy cập bảy dòng. Kỳ vọng quyền phải được thử bằng đường đọc đã phê duyệt cho U_A.

Nhánh ngoại lệ quan trọng: nếu không xác minh được danh tính hoặc mốc dữ liệu của một bên, giữ trạng thái **BLOCKED_CONTEXT** cho bên đó. Hai bên còn lại vẫn có thể tiếp tục kiểm phần độc lập, nhưng gói nghiệm thu ba bên chưa đạt.

### 3.5. Đầu ra và tiêu chí chấp nhận đầu-cuối

Đầu ra hoàn chỉnh của lượt bình thường là hợp đồng mục 2, fixture và bảng chuẩn mục 3.2–3.3, manifest S-01/E-01/B-01 ở mục 4, bộ so tự chứa mục 6 và kết luận mục 8. Bảng dưới gói kết quả mong đợi của AT-01: mỗi điểm giữ đúng R01–R07 một lần, hai nhóm tiền được so riêng. Đây là kết quả **mô phỏng theo thiết kế của bộ so**, không phải bằng chứng rằng ba ứng dụng đã kết nối hoặc thực thi.

| Điểm đọc mô phỏng | Tập dòng / chứng từ kỳ vọng | A100/EUR | A100/USD | Kết quả phép so với O | Trạng thái runtime |
|---|---|---:|---:|---|---|
| S-01 / SAP | R01–R07; 7 dòng / 6 chứng từ | 1400.00 | 60.00 | PASS trên bản sao synthetic | Chưa chạy |
| E-01 / Excel | R01–R07; 7 dòng / 6 chứng từ | 1400.00 | 60.00 | PASS trên bản sao synthetic | Chưa chạy |
| B-01 / BI | R01–R07; 7 dòng / 6 chứng từ | 1400.00 | 60.00 | PASS trên bản sao synthetic | Chưa chạy |

Các số đếm, tổng dương/âm/absolute của từng nhóm vẫn phải khớp mục 3.3; bảng tóm tắt này không thay bằng chứng theo khóa. Với sandbox được phép, người kiểm điền quan sát thực và tham chiếu lượt chạy riêng thay vì chép PASS từ bảng.

| Đầu vào đã chốt (Given) | Phép kiểm (When) | Đầu ra và quyết định bắt buộc (Then) |
|---|---|---|
| NET_DOC_V1/S1/U_A, ba manifest cùng ngữ cảnh và đầu ra đúng fixture | So từng S/E/B với O, kiểm cấu trúc trước tập khóa và giá trị | Đủ bảy khóa, sáu chứng từ và hai nhóm đúng bảng; chỉ chấp nhận mức bằng chứng đã thực hiện, runtime còn chưa chạy |
| Ca riêng AT-03: E bỏ R04 có amount 0 | So khóa và số chứng từ trước tổng nhóm | E FAIL độ phủ: sáu dòng/năm chứng từ dù net vẫn 1400 EUR và 60 USD; chưa chấp nhận gói ba bên |
| Ca riêng AT-04: B đổi R02 thành 300 và R05 thành 200 EUR | So amount trên hai khóa cùng đơn vị | B FAIL chi tiết, delta +50/-50 EUR và abs delta 100 EUR; net delta 0 không xóa ngoại lệ |
| Dữ liệu của một bên khớp nhưng identity hoặc snapshot chưa xác minh | Áp cổng ngữ cảnh trước khi ghi kết luận | Giữ BLOCKED_CONTEXT cho bên đó; tiếp tục phần độc lập được phép, không ghi gói ba bên đã đạt và không mở rộng quyền |

Các ca là độc lập, không cộng dồn. Mẫu hồ sơ REC-AT04-B-01 ở mục 8 giữ chính hai khóa sai, kết luận và điều kiện thử lại để quyết định không bị tách khỏi bằng chứng.

## 4. Chuẩn bị ba đầu ra mà không làm sai chính bằng chứng

### 4.1. Một manifest cho mỗi lượt, không một phiếu chung mơ hồ

Ví dụ sau là **manifest mô phỏng đã điền** cho lượt chính U_A. Các nhãn phiên bản chỉ thuộc bài học, không phải tên đối tượng kỹ thuật SAP có thật.

| Trường | S-01 | E-01 | B-01 |
|---|---|---|---|
| Điểm đọc | SAP mô phỏng | Excel mô phỏng | BI mô phỏng |
| Chỉ tiêu | NET_DOC_V1 | NET_DOC_V1 | NET_DOC_V1 |
| Model/version | LAB_NET_V1 | LAB_NET_V1 | LAB_NET_V1 |
| Nguồn/client | ERP_A/100 | ERP_A/100 | ERP_A/100 |
| Persona/phạm vi | U_A/A100 | U_A/A100 | U_A/A100 |
| FY/PERIOD/STATE | 2026/011/POSTED | 2026/011/POSTED | 2026/011/POSTED |
| Snapshot | S1 | S1 | S1 |
| Grain kiểm chi tiết | Khóa sáu thành phần | Khóa sáu thành phần | Khóa sáu thành phần |
| Đơn vị amount | Tiền giao dịch theo dòng | Không đổi | Không đổi |
| Bằng chứng danh tính | Mô phỏng U_A | Mô phỏng U_A | Mô phỏng U_A |
| Mức thực thi | Dữ liệu trong bài | Dữ liệu trong bài | Dữ liệu trong bài |
| Runtime hệ thống thật | Chưa chạy | Chưa chạy | Chưa chạy |

Khi làm trên sandbox thật được cấp phép, thêm build client/connector, nơi chạy, mã query/lượt tải thành công và tham chiếu xác nhận identity. Không điền giả rằng đã xác minh chỉ vì phiếu cần có ô đó. Một ô “chưa xác minh” phải tác động tới quyết định, không bị bỏ qua sau bảng số đẹp.

### 4.2. Điểm SAP: báo cáo nguồn cũng cần bị kiểm

Đọc đúng đối tượng và phiên bản đã duyệt, truyền biến năm/kỳ và phạm vi theo hợp đồng. Lưu điều kiện có hiệu lực, không chỉ ảnh hộp prompt. Nếu SAP report không giữ grain dòng, cần lấy bằng chứng chi tiết từ một đường đã được phê duyệt riêng, hoặc chỉ nghiệm thu ở mức tổng hợp.

[SAP Learning về kiểm đầu ra calculation view](https://learning.sap.com/courses/developing-data-models-with-sap-hana-cloud/checking-the-output-of-a-calculation-view_c1e23968-e5d7-4e4a-9ed9-3feb6bbb0342) mô tả Data Preview và việc xem câu truy vấn sinh kết quả; tài liệu cũng phân biệt ngữ cảnh người thực thi. Trong bài, điều rút ra là phải ghi **câu hỏi và ngữ cảnh thực đọc**. Một preview bằng người kỹ thuật không tự thay bằng chứng báo cáo người dùng cuối, và một đối tượng HANA bên dưới không tự thay hợp đồng của một BW Query hay analytic model.

Cổng SAP đạt khi đầu ra được so với O đúng mức, không phải khi biểu tượng triển khai thành công hoặc một câu SELECT trả số. Không sửa chứng từ để làm O khớp S. Nếu nguồn nghiệp vụ và mô hình SAP bất đồng, giữ cả hai bằng chứng và chuyển chủ nghiệp vụ xác nhận định nghĩa trước khi chỉnh tầng ngoài.

### 4.3. Điểm Excel: phân biệt bảng kết nối với ô bổ sung

Chỉ rõ workbook dùng add-in, Power Query hay một bảng fixture học tập. Không gộp chúng thành khả năng chung của “Excel”. Trong case, có thể đặt bảng bảy dòng U_A vào Table `T_CTL` để kiểm số kỳ vọng; việc đó là mô phỏng, không phải xác nhận một add-in SAP đã trả bảy dòng ấy.

Khi có nhiều data source, xác nhận prompt và lần refresh của đúng bảng đang so. [SAP Learning về biến và prompt](https://learning.sap.com/courses/creating-workbooks-using-the-sap-analytics-cloud-add-in-for-microsoft-excel/working-with-variables-and-prompts-in-the-sap-analytics-cloud-add-in-for-microsoft-excel_a4486385-f089-4d5c-b4b8-9aa5ae10440e) nêu phạm vi prompt ở workbook hoặc bảng trong add-in tương ứng. Hồ sơ bài vì thế ghi table/data source cụ thể; không dùng lựa chọn của một bảng làm bằng chứng cho tất cả worksheet.

Với `T_CTL` đã chứa **đúng các dòng được phép của lượt U_A**, ba công thức minh họa cho nhóm EUR là:

```excel
=SUMIFS(T_CTL[AMOUNT_TXN],T_CTL[COMPANY],"A100",T_CTL[CURRENCY],"EUR")
=COUNTIFS(T_CTL[COMPANY],"A100",T_CTL[CURRENCY],"EUR")
=SUMIFS(T_CTL[AMOUNT_TXN],T_CTL[COMPANY],"A100",T_CTL[CURRENCY],"EUR",T_CTL[AMOUNT_TXN],">0")
```

Kết quả tương ứng là 1400, 5 và 1500. Công thức dùng tên hàm tiếng Anh và dấu phẩy; bản Excel theo locale khác có thể cần dấu phân cách khác. Điều kiện năm/kỳ/trạng thái/snapshot đã được giữ trong `T_CTL` của lượt, không được lược bỏ nếu bảng còn chứa fixture đầy đủ. Công thức này **không** kiểm tập khóa hai chiều, quyền hay NULL đầy đủ; nó chỉ là một số kiểm soát bổ sung.

Không dùng việc đổi format hai số lẻ để tuyên bố giá trị nền đã được làm tròn đúng. Không chọn `SUM(DISTINCT)` về mặt ý tưởng bằng cách xóa các amount giống nhau. Hai dòng 250 có hai khóa hợp lệ phải còn nguyên. Dòng R04 có amount 0 cũng không được bỏ chỉ vì ô hiển thị trống theo format.

### 4.4. Điểm BI: kiểm riêng dữ liệu nạp và ngữ cảnh visual

Ghi rõ BI dùng mô hình nhập hay truy vấn trực tiếp, đầu ra đang so là bảng dòng, bảng tổng hợp hay số của visual. Theo [Microsoft về SAP BW Import và DirectQuery](https://learn.microsoft.com/en-us/power-query/connectors/sap-bw/import-vs-directquery), đường Import tạo tập phẳng rồi lưu dữ liệu; thao tác tổng hợp tiếp trong visual có thể khác kết quả chỉ tiêu không cộng được ở nguồn. Ở đây NET_DOC_V1 cộng được **trong cùng currency và phạm vi**, nhưng vẫn phải chốt grain và loại tổng hợp.

Tạo góc nhìn kiểm có đủ COMPANY/FY/PERIOD/CURRENCY và measure nền, rồi so với hai nhóm U_A. Thử thêm DOC/ITEM trong lớp bằng chứng chi tiết đã được phép; so cả khóa và số lần xuất hiện. Không lấy số dòng của visual đã gộp làm số dòng chứng từ.

Nếu dùng chức năng xuất của Power BI để lấy bằng chứng, ghi đúng lựa chọn xuất và mức dữ liệu. [Microsoft phân biệt dữ liệu tóm tắt với dữ liệu nền khi xuất](https://learn.microsoft.com/en-us/power-bi/visuals/power-bi-visualization-export-data); quyền, filter và loại xuất đều liên quan tới nội dung nhận được. Vì vậy, file hai dòng summarized không tự chứng minh đủ bảy dòng nguồn. Nếu xuất không được phép hoặc bị giới hạn, giữ trạng thái chưa đủ bằng chứng; không tìm cách lấy dữ liệu ẩn hay vượt giới hạn.

## 5. Thực hiện phép đối chiếu theo thứ tự có thể bác bỏ

### 5.1. Cổng ngữ cảnh trước, số tiền sau

Với mỗi S/E/B, kiểm manifest trước: định nghĩa, object/version, danh tính/phạm vi, snapshot, năm/kỳ/trạng thái và đơn vị. Nếu khác, phân loại khác ngữ cảnh; chưa tính một delta tiền chung như thể hai bên cùng câu hỏi.

Ví dụ, S đọc S2 còn E/B đọc S1: không gọi E/B “thiếu 10 EUR” trước khi xác nhận thay đổi R02. Cần chạy lại cùng checkpoint hoặc mở lượt S2 với bộ kỳ vọng riêng. Thay nhãn S1 thành S2 mà giữ số cũ không phải xử lý chênh lệch.

Đừng sửa đầu ra quan sát bằng một bộ lọc để nó khớp O trước khi lưu ngoại lệ. Nếu U_A nhìn thấy R08, việc xóa R08 khỏi file đối chiếu sẽ làm mất bằng chứng thừa phạm vi. Lưu kết quả phép kiểm trong giới hạn được phép, dừng thu thêm và chuyển người phụ trách; không phát tán dữ liệu thật ngoài quyền.

### 5.2. Kiểm cấu trúc và tính duy nhất

- Các thành phần khóa bắt buộc có giá trị, đúng kiểu mã và giữ số 0 đầu.
- Một khóa dòng chỉ xuất hiện một lần trong snapshot. `COUNT(*)` và số khóa distinct phải khớp khi hợp đồng là một dòng một khóa.
- Thuộc tính currency, period, state và snapshot có mặt để so riêng.
- Amount là số đúng miền, hoặc biểu diễn thiếu rõ ràng; một chuỗi lỗi hay NULL không được tự biến thành 0.
- Không có dòng subtotal/header/nhãn tổng trà trộn vào dữ liệu chi tiết.

Khóa trùng ở một phía làm phép join đối chiếu có thể nhân dòng. Dừng kết luận chi tiết, báo phía có trùng và khóa liên quan; không gộp amount trước để biến hai dòng thành một dòng “đúng tổng”. Một quy tắc nguồn thực tế cho phép nhiều phiên bản phải được mô tả lại bằng grain/version hợp lệ, không vá sau khi thấy số lệch.

### 5.3. So tập khóa hai chiều, sau đó so giá trị

Với E so O, tạo ba nhóm: khóa chỉ ở O, khóa chỉ ở E và khóa ở cả hai. Làm tương tự cho S và B. Nhóm chỉ ở O là thiếu so với kỳ vọng; nhóm chỉ ở đầu ra là thừa so với hợp đồng, chưa tự xác định nguyên nhân do quyền hay query.

Trên phần giao có đúng một dòng mỗi phía, so PERIOD/STATE/CURRENCY/SNAP cùng amount. Không thêm CURRENCY vào khóa chỉ để một dòng bị đổi EUR sang USD biến thành “hai dòng không liên quan”. Khóa ổn định giúp nêu được thuộc tính nào bị đổi.

Delta amount chỉ có nghĩa khi đơn vị hai phía tương thích. Nếu cùng khóa nhưng currency khác, phân loại sai thuộc tính/không so tiền; không lấy 250 USD trừ 250 EUR rồi ghi delta 0. Với tiền cùng currency, giữ delta theo từng khóa và tổng trị tuyệt đối delta trong **chính currency ấy**.

### 5.4. So số kiểm soát ở nhóm và drill-down

Sau cổng khóa, so bộ đo cho từng COMPANY/FY/PERIOD/CURRENCY:

- Số dòng, số khóa và số chứng từ theo hợp đồng.
- Số amount đã biết và số thiếu.
- Tổng có dấu, tổng dương, tổng âm và tổng trị tuyệt đối.
- Tập nhóm kỳ vọng và nhóm thực, kể cả trường hợp không có nhóm.
- Kết quả khi drill xuống DOC rồi ITEM, và khi trở về tổng nhóm.

Một dòng chứng từ không được biến mất khi chỉ thay bố cục xem. Tuy vậy, nếu người dùng thực sự chọn thêm filter, đó là ngữ cảnh khác cần O khác. Ghi rõ hành động là thay chiều hiển thị hay thay tập dữ liệu, không gọi mọi thay đổi kết quả là lỗi tổng hợp.

Tổng dương/âm/absolute giúp khoanh vùng nhưng không thay so từng dòng. Với R02 tăng 50 và R05 giảm 50, cả hai vẫn dương; net, phần dương, phần âm và absolute của nhóm đều giữ nguyên. Chỉ đối chiếu amount theo khóa mới chứng minh hai dòng sai.

## 6. Bộ so tham chiếu chỉ tính trên dữ liệu tổng hợp

Đoạn JavaScript dưới đây tự chứa và không cần thư viện ngoài. Nó định nghĩa fixture, tạo O cho U_A/U_AB, tính bảng kiểm soát và thử vài quan sát giả lập. Không đọc file, không gọi API và không kết nối SAP/Excel/BI. Có thể chạy bằng môi trường JavaScript hỗ trợ BigInt; đầu ra chỉ là kết quả tính toán học tập.

Amount được giữ dạng chuỗi có đúng hai chữ số lẻ rồi chuyển sang số nguyên cent. Đây là lựa chọn cho fixture EUR/USD của bài, **không** áp đặt rằng mọi đồng tiền hoặc mọi chỉ tiêu SAP có scale bằng hai. `RID` phục vụ trình bày, không dùng làm khóa nghiệp vụ. Hàm so không lọc hoặc sửa đầu ra quan sát trước khi kiểm.

```javascript
const raw = [
  ["R01","ERP_A","100","A100","2026","011","D001","010","POSTED","EUR","1000.00"],
  ["R02","ERP_A","100","A100","2026","011","D001","020","POSTED","EUR","250.00"],
  ["R03","ERP_A","100","A100","2026","011","D002","010","POSTED","EUR","-100.00"],
  ["R04","ERP_A","100","A100","2026","011","D003","010","POSTED","EUR","0.00"],
  ["R05","ERP_A","100","A100","2026","011","D004","010","POSTED","EUR","250.00"],
  ["R06","ERP_A","100","A100","2026","011","D005","010","POSTED","USD","80.00"],
  ["R07","ERP_A","100","A100","2026","011","D006","010","POSTED","USD","-20.00"],
  ["R08","ERP_A","100","B200","2026","011","D001","010","POSTED","EUR","700.00"],
  ["R09","ERP_A","100","B200","2026","011","D007","010","POSTED","EUR","-50.00"],
  ["R10","ERP_A","100","A100","2026","012","D008","010","POSTED","EUR","300.00"],
  ["R11","ERP_A","100","A100","2025","011","D009","010","POSTED","EUR","400.00"],
  ["R12","ERP_A","100","A100","2026","011","D010","010","DRAFT","EUR","500.00"],
  ["R13","ERP_A","200","A100","2026","011","D011","010","POSTED","EUR","600.00"],
  ["R14","ERP_B","100","A100","2026","011","D012","010","POSTED","EUR","900.00"],
  ["R15","ERP_A","100","A100","2026","010","D013","010","POSTED","EUR",null],
  ["R16","ERP_A","100","B200","2026","011","D014","010","POSTED","USD","50.00"]
];
const cols = ["RID","SOURCE","CLIENT","COMPANY","FY","PERIOD",
              "DOC","ITEM","STATE","CURRENCY","AMOUNT_TXN"];
const rows = raw.map(a => ({...Object.fromEntries(cols.map((c,i)=>[c,a[i]])),SNAP:"S1"}));
const keyCols = ["SOURCE","CLIENT","COMPANY","FY","DOC","ITEM"];
const attrs = ["SNAP","PERIOD","STATE","CURRENCY"];
const key = r => JSON.stringify(keyCols.map(c=>r[c]));
const docKey = r => JSON.stringify(keyCols.slice(0,-1).map(c=>r[c]));
const clone = a => a.map(r=>({...r}));
function cents(s) {
  if (typeof s !== "string" || !/^-?\d+\.\d{2}$/.test(s)) throw Error("INVALID_AMOUNT");
  const neg=s.startsWith("-");
  const [a,b]=(neg?s.slice(1):s).split(".");
  const n=BigInt(a)*100n+BigInt(b);
  return neg?-n:n;
}
function money(n) {
  const neg=n<0n, v=neg?-n:n;
  return (neg?"-":"")+(v/100n).toString()+"."+(v%100n).toString().padStart(2,"0");
}
function oracle(persona) {
  const companies = persona==="U_A"?["A100"]:persona==="U_AB"?["A100","B200"]:null;
  if (!companies) throw Error("UNKNOWN_PERSONA");
  return rows.filter(r=>r.SNAP==="S1" && r.SOURCE==="ERP_A" && r.CLIENT==="100"
    && r.FY==="2026" && r.PERIOD==="011" && r.STATE==="POSTED" && companies.includes(r.COMPANY));
}
function index(a) {
  const m=new Map();
  for (const r of a) {
    for (const c of [...keyCols,...attrs]) {
      if (typeof r[c]!=="string" || r[c].length===0) throw Error("INVALID_FIELD:"+c);
    }
    cents(r.AMOUNT_TXN);
    const k=key(r);
    if(m.has(k)) throw Error("DUPLICATE_KEY:"+k);
    m.set(k,r);
  }
  return m;
}
function controls(a) {
  index(a); // Từ chối thiếu amount/khóa và trùng khóa trước tổng hợp.
  const g=new Map();
  for (const r of a) {
    const k=JSON.stringify([r.COMPANY,r.FY,r.PERIOD,r.CURRENCY]);
    if(!g.has(k)) g.set(k,{rows:0,docs:new Set(),net:0n,pos:0n,neg:0n,abs:0n});
    const z=g.get(k), n=cents(r.AMOUNT_TXN);
    z.rows++; z.docs.add(docKey(r)); z.net+=n;
    if(n>0n)z.pos+=n; if(n<0n)z.neg+=n; z.abs+=n<0n?-n:n;
  }
  return [...g].sort(([a],[b])=>a.localeCompare(b)).map(([group,z])=>({
    group:JSON.parse(group),rows:z.rows,docs:z.docs.size,
    net:money(z.net),positive:money(z.pos),negative:money(z.neg),absolute:money(z.abs)
  }));
}
function compare(expected,observed) {
  let e,o;
  try {e=index(expected);o=index(observed);}
  catch(err){return {status:"BLOCKED_STRUCTURE",reason:err.message};}
  const missing=[],extra=[],changed=[];
  for(const [k,r] of e) {
    if(!o.has(k)){missing.push(r.RID);continue;}
    const s=o.get(k), fields=attrs.filter(c=>r[c]!==s[c]);
    if(cents(r.AMOUNT_TXN)!==cents(s.AMOUNT_TXN))fields.push("AMOUNT_TXN");
    if(fields.length) changed.push({rid:r.RID,fields,
      currency:r.CURRENCY===s.CURRENCY?r.CURRENCY:null,
      delta:r.CURRENCY===s.CURRENCY?money(cents(s.AMOUNT_TXN)-cents(r.AMOUNT_TXN)):null});
  }
  for(const [k,r] of o)if(!e.has(k))extra.push(r.RID);
  return {status:missing.length||extra.length||changed.length?"FAIL":"PASS",
          missing,extra,changed};
}
const O=oracle("U_A");
console.log("O_U_A",JSON.stringify(controls(O)));
console.log("O_U_AB",JSON.stringify(controls(oracle("U_AB"))));
for(const endpoint of ["SAP","EXCEL","BI"]) {
  console.log(endpoint+"_SIMULATED",JSON.stringify(compare(O,clone(O))));
}
console.log("MISSING_ZERO",JSON.stringify(compare(O,O.filter(r=>r.RID!=="R04"))));
const compensated=clone(O).map(r=>r.RID==="R02"?{...r,AMOUNT_TXN:"300.00"}:
  r.RID==="R05"?{...r,AMOUNT_TXN:"200.00"}:r);
console.log("COMPENSATED",JSON.stringify(compare(O,compensated)));
console.log("COMPENSATED_CONTROLS",JSON.stringify(controls(compensated)));
console.log("DUPLICATE",JSON.stringify(compare(O,[...clone(O),{...O[1]}])));
const wrongCurrency=clone(O).map(r=>r.RID==="R02"?{...r,CURRENCY:"USD"}:r);
console.log("WRONG_CURRENCY",JSON.stringify(compare(O,wrongCurrency)));
const missingAmount=clone(O).map(r=>r.RID==="R02"?{...r,AMOUNT_TXN:null}:r);
console.log("MISSING_AMOUNT",JSON.stringify(compare(O,missingAmount)));
```

Kết quả cần đọc, không chỉ tìm chữ PASS:

- `SAP_SIMULATED`, `EXCEL_SIMULATED`, `BI_SIMULATED` đều PASS vì được cố ý tạo từ bản sao O. Điều này chỉ thử bộ so ở ca bình thường, **không** chứng minh ba sản phẩm thật đúng.
- `MISSING_ZERO` là FAIL, `missing=["R04"]`, không có thay đổi amount trên phần giao. Net của hai nhóm vẫn giữ 1400 EUR và 60 USD.
- `COMPENSATED` là FAIL với R02 delta +50 EUR và R05 delta -50 EUR. Bảng `COMPENSATED_CONTROLS` giống bảng gốc ở mọi số kiểm soát đã in; đây là giới hạn có chủ đích của phép so tổng.
- `DUPLICATE` là BLOCKED_STRUCTURE vì cùng khóa D001/020 xuất hiện hai lần. Không chạy join đối chiếu nhiều-nhiều để lấy một delta có vẻ đáng tin.
- `WRONG_CURRENCY` là FAIL do CURRENCY của R02 đổi. Delta tiền của dòng đó được để NULL; không trừ hai đơn vị khác nhau.
- `MISSING_AMOUNT` là BLOCKED_STRUCTURE. Không có số tổng đầy đủ nào được bộ so cấp phép từ một dòng amount thiếu.

Bộ so chưa kiểm connector, manifest, danh tính hay giao diện. Cổng ngữ cảnh phải được thực hiện trước theo mục 5. Nó cũng không phải bộ nghiệm thu tổng quát cho mọi kiểu số hoặc mọi grain. Sử dụng nó để hiểu phép đối chiếu, không đưa nguyên mã vào hệ thống sản xuất khi chưa thiết kế thêm các giới hạn dữ liệu, quy tắc hợp đồng và xử lý lỗi phù hợp.

## 7. Dung sai, số học và cách kết luận khi ba số gần nhau

### 7.1. Chọn dung sai trước, không sau khi xem chênh lệch

Fixture chỉ có EUR/USD với amount hai số lẻ, không có chuyển đổi. Kỳ vọng là **0 cent sai lệch** tại từng khóa và tổng nhóm. Số khóa thiếu/thừa/trùng, khác currency hoặc khác kỳ cũng có ngưỡng bằng 0. Một khoản chênh 0.01 không được tự chấp nhận vì “rất nhỏ” trong hợp đồng này.

Một triển khai khác có chuyển đổi hoặc giá trị nhiều số lẻ có thể cần quy tắc khác. Trước khi chạy, ghi rõ: đại lượng nào được áp ngưỡng; tại cấp dòng hay tổng; absolute/relative; mẫu số 0 xử lý thế nào; currency nào; rounding ở đâu; ai phê duyệt; phần vượt ngưỡng được báo ra sao. Không áp một ngưỡng tương đối chung cho cả nhóm 0 và nhóm một triệu, rồi coi mọi khác biệt nhỏ là vô hại.

| Loại khác biệt | Xử lý trong bài | Vì sao không được gộp vào “làm tròn” |
|---|---|---|
| Thiếu R04 có amount 0 | FAIL độ phủ | Sai tập khóa dù tiền không đổi |
| R02 tăng 0.01 EUR | FAIL giá trị | Hợp đồng tiền theo cent yêu cầu bằng nhau |
| Hai delta +50/-50 EUR | FAIL chi tiết | Tổng net bằng 0 không xóa hai amount sai |
| CURRENCY của R02 đổi | FAIL thuộc tính; không so delta tiền | Hai đơn vị không thể bù nhau |
| Snapshot S1 khác S2 | BLOCKED_CONTEXT cho phép so chính | Khác mốc, chưa phải sai lệch cùng dữ liệu |
| Một bên hiển thị 1.4K, bên khác 1400.00 | Kiểm giá trị nền trước, rồi kiểm format | Có thể chỉ khác trình bày hoặc cũng có lỗi nền |

### 7.2. Giữ kiểu và scale qua đường đối chiếu

[Microsoft về kiểu dữ liệu Power Query](https://learn.microsoft.com/en-us/power-query/data-types) phân biệt số thập phân dấu phẩy động với Fixed Decimal và mô tả tác động của locale khi chuyển kiểu. Không suy rằng cùng chữ “decimal” trong mọi tầng luôn có cùng precision/scale. Trong case, dùng chuỗi amount chuẩn và số nguyên cent giúp phép tính tham chiếu không phụ thuộc dấu phân cách hay số nhị phân.

Đừng đọc chuỗi `1,400.00` bằng một locale không tương thích rồi coi lỗi chuyển kiểu là NULL hợp lệ. Đừng dùng `ROUND(actual-expected,2)=0` như tấm vé xóa mọi sai lệch nền; ngưỡng so cần theo hợp đồng, còn format hiển thị là kiểm khác. Với dữ liệu thật, phải kiểm cả miền số, scale nguồn và nơi chuyển kiểu, không chỉ giá trị hiện tại nhỏ vừa đủ.

Một khoản chiết khấu hoặc đảo đã có dấu âm phải được giữ. Nếu một giao diện dùng quy tắc trình bày khác, ghi mapping dấu đã xác nhận rồi so trên biểu diễn chuẩn; không tự lấy ABS hoặc nhân -1 để tổng đẹp. [Microsoft về chi tiết BW connector](https://learn.microsoft.com/en-us/power-query/connectors/sap-bw/implementation-details) mô tả những khác biệt về scale, dấu và ý nghĩa tổng tiền cần lưu ý. Bài dùng cảnh báo đó làm lý do kiểm hợp đồng riêng, không khẳng định mọi BW query đều có lỗi dấu hoặc mọi connector đều hành xử giống nhau.

### 7.3. Không dùng đa số phiếu để quyết định đúng sai

Nếu S và E bằng 1400 EUR còn B bằng 1410 EUR, hai phiếu không thắng một phiếu. Có thể B đọc S2 đúng, S/E còn S1; cũng có thể B sai mapping. Trước hết xem manifest, sau đó truy khóa tạo delta rồi mới kết luận.

Tương tự, nếu cả ba cùng bằng 1410 nhưng O của S1 là 1400, không chỉnh O lên 1410 để đóng việc. Xác nhận mốc và hợp đồng với chủ dữ liệu. Nếu chủ nghiệp vụ phê duyệt một phiên bản mới, lưu phiên bản đó và chạy bộ ca tương ứng; giữ lại kết quả cũ như bằng chứng của lượt cũ, không ghi đè lịch sử kiểm thử.

## 8. Ma trận ca nghiệm thu và hồ sơ kết luận đã điền

### 8.1. Các ca độc lập có đầu vào và kỳ vọng rõ

Mỗi ca sau bắt đầu lại từ fixture S1 gốc, trừ khi nêu rõ S2. Không cộng dồn thay đổi. “Quan sát” ở đây là biến thể được tạo trong bài; khi có sandbox thật, cột kết quả thực phải được điền từ lượt chạy đó, không sao chép kỳ vọng.

| Ca | Đầu vào/thay đổi riêng | Kỳ vọng và cổng phải quyết định |
|---|---|---|
| AT-01 | S/E/B đều mô phỏng U_A đúng S1 | Mỗi bên đủ R01–R07; 7 dòng/6 chứng từ; 1400 EUR và 60 USD; so chi tiết và nhóm đều PASS trong mô phỏng |
| AT-02 | Lặp AT-01 cho U_AB | Đủ R01–R09/R16; 10 dòng/9 chứng từ; bốn nhóm mục 3.3; không lấy kết quả này thay U_A |
| AT-03 | E thiếu riêng R04 | FAIL độ phủ: 6 dòng/5 chứng từ, EUR còn 4 dòng/3 chứng từ; net hai nhóm không đổi |
| AT-04 | B: R02=300, R05=200 | FAIL giá trị hai khóa; delta +50/-50 EUR; tổng abs delta 100 EUR, net delta 0 EUR |
| AT-05 | B lặp thêm R02 | BLOCKED_STRUCTURE; nếu chỉ cộng thì EUR thành 1650, 6 dòng nhưng 4 chứng từ; không dùng tổng sau gộp để tha lỗi |
| AT-06 | E gồm thêm R12/DRAFT | FAIL thừa khóa R12; EUR thành 1900; xem lại trạng thái thực truyền, chưa kết luận do quyền công ty |
| AT-07 | Lượt U_A trả thêm riêng R08 | FAIL thừa phạm vi; EUR thành 2100 và B200 xuất hiện; dừng thu thêm dữ liệu thật, không lọc hậu kỳ để che lỗi |
| AT-08 | SAP hiển thị hai dòng nhóm, E có bảy dòng chi tiết đúng | So hai nhóm với bảng nhóm, so chi tiết ở lớp bằng chứng riêng; không báo mất năm dòng chỉ từ layout |
| AT-09 | B đổi CURRENCY của R02 thành USD | FAIL thuộc tính; A100/EUR còn 1150, USD thành 310; không coi amount 250 không đổi là đạt |
| AT-10 | E có R02 amount NULL | BLOCKED_STRUCTURE; phần EUR biết còn 1150 nhưng chưa là tổng đầy đủ; giữ ngoại lệ R02 |
| AT-11 | S2 là bản thay thế S1, chỉ R02=260, các dòng khác không đổi; B vẫn S1 | BLOCKED_CONTEXT khi đối chiếu S2 với S1. Với O_S2 riêng: U_A/EUR=1410, USD=60; phải giữ phiên bản mới và chạy lại cùng mốc |
| AT-12 | Lượt riêng chọn kỳ 012, U_A, các điều kiện khác giữ nguyên | Chỉ R10, một dòng/một chứng từ/300 EUR; USD không có nhóm phát sinh, không tự tạo giao dịch USD bằng 0 |
| AT-13 | B trả đúng tổng nhóm nhưng không có chi tiết hoặc bằng chứng truy vết được phép | Có thể ghi đạt mức tổng hợp sau các cổng phù hợp; cam kết mức dòng chưa đủ bằng chứng, không ghi đạt toàn bộ |
| AT-14 | Đổi thành kỳ 010 với cùng U_A | Có R15 nhưng amount thiếu: chưa công bố tổng đầy đủ, không đổi NULL thành 0; không kế thừa kết quả đầy đủ kỳ 011 |
| AT-15 | E/BI đều là bản xuất từ chính S, cả ba cùng bỏ R04 | Ba bên khớp nhau nhưng cùng FAIL với O; phát hiện thiết kế chuẩn vòng tròn |
| AT-16 | Dữ liệu khớp nhưng chưa xác minh identity của đường dịch vụ | BLOCKED_CONTEXT cho đường ấy; Desktop đạt không tự chấp thuận service |

AT-12 là thử đổi ngữ cảnh có chủ ý với O mới, không phải lỗi của AT-01. AT-11 cũng tách hai snapshot; S2 **thay** S1, không phải union S1 với S2. Không lấy dòng R02 của cả hai snapshot cộng thành hai giao dịch.

### 8.2. Hồ sơ phát hiện lỗi bù trừ

Ví dụ hồ sơ giả lập **REC-AT04-B-01** có đủ dữ kiện để người khác lặp phép kiểm:

```text
Chỉ tiêu: NET_DOC_V1; model LAB_NET_V1; persona U_A.
Ngữ cảnh: ERP_A/100, S1, A100, FY2026/PERIOD011, POSTED.
Đầu ra bị kiểm: B-01 mô phỏng; mức chi tiết khóa sáu thành phần.
Kỳ vọng: 7 dòng, 6 chứng từ; A100/EUR 1400.00; A100/USD 60.00.
Quan sát giả lập: bộ đếm và tất cả tổng nhóm vẫn khớp.
Khóa 1: ERP_A/100/A100/2026/D001/020, EUR.
  Expected=250.00; observed=300.00; delta=+50.00.
Khóa 2: ERP_A/100/A100/2026/D004/010, EUR.
  Expected=250.00; observed=200.00; delta=-50.00.
Net delta EUR=0.00; tổng trị tuyệt đối delta EUR=100.00.
Phân loại: FAIL giá trị chi tiết, không phải rounding hoặc thiếu khóa.
Chưa biết: bước nào của một hệ thống thật gây ra thay đổi này.
Quyết định: chưa nghiệm thu B-01 cho mức dòng hoặc gói ba bên.
Bước tiếp: điều tra mapping/biến đổi được phép, rồi chạy lại AT-01/AT-04
và các ca liên quan; không sửa chứng từ nguồn hoặc thay O để khớp.
Mức bằng chứng: fixture và chương trình tham chiếu; chưa chạy sản phẩm thật.
```

Hồ sơ không khẳng định “Power BI tính sai” chỉ vì B là bên khác O. B có thể nhận sai dữ liệu từ một bước trước đó. Phân loại quan sát và nguyên nhân là hai phần khác nhau; chỉ kết luận nguyên nhân khi có bằng chứng ở ranh giới tương ứng.

### 8.3. Một kết luận có điều kiện nhưng không đánh tráo phạm vi

| Cổng của gói mô phỏng | Kết quả trong bài | Tác động tới kết luận |
|---|---|---|
| Hợp đồng và số kỳ vọng | Đã công bố đủ, tính kiểm lại được từ fixture | Có nền tảng cho phép đối chiếu |
| AT-01/AT-02 bình thường | Bộ so tạo kết quả đúng trên bản sao synthetic | Kiểm được case bình thường của bộ so, không chứng nhận SAP/Excel/BI |
| Ca mất/nhân/đổi/thiếu amount | Phát hiện theo kỳ vọng | Chứng minh vì sao cần cổng chi tiết và cấu trúc |
| Quyền và identity thật | Chưa có hệ thống/phiên được kiểm | Chưa nghiệm thu quyền của bất kỳ triển khai thật nào |
| Connector, refresh, dịch vụ thật | Chưa chạy | Chưa có kết luận vận hành hoặc bàn giao sản xuất |

Cách viết phù hợp: “Bộ dữ liệu và quy trình mô phỏng NET_DOC_V1 đã có oracle, các ca phát hiện sai và hồ sơ quyết định. Chưa có bằng chứng runtime SAP/Excel/BI nên chưa nghiệm thu triển khai. Khi chạy sandbox được cấp phép, chỉ chấp nhận từng đường sau khi cổng ngữ cảnh, dữ liệu và phạm vi cam kết đều đạt.”

Nếu một yêu cầu chỉ cần bảng tổng hợp, chủ nghiệp vụ có thể phê duyệt rõ mức tổng hợp đó và ghi rằng chưa bảo đảm chi tiết. Đây là thay đổi phạm vi phải được chấp thuận, không phải người kiểm tự bỏ AT-04 để hoàn tất một cam kết mức dòng đang thất bại.

### 8.4. Tổ chức gói bằng chứng đủ dùng

Gói bàn giao nên có manifest chỉ tiêu và phiên bản, mô tả O, bảng expected/observed theo từng ca và điểm đọc, danh sách khóa chênh cùng trạng thái xử lý, kết luận phạm vi, người xác nhận và điều kiện chạy lại. Các tên S-01/E-01/B-01 và REC-AT04-B-01 là mã tham chiếu trong tài liệu, không phải yêu cầu tạo thêm file ở bài học này.

Kiểm checksum của một file giúp chứng minh file không bị thay sau lúc nhận; nó không chứng minh định nghĩa nghiệp vụ đúng, người nhận được phép xem hoặc file đủ dòng. Vì vậy, fingerprint đi cùng manifest và số kiểm soát, không thay chúng. Trước khi chia sẻ thật, kiểm cả cột ẩn, trang ẩn, dữ liệu đã lưu và người nhận theo chính sách; không mở dữ liệu không thuộc quyền chỉ để điều tra. Chỉ giao bằng chứng tối thiểu cần thiết và được phê duyệt.

Chạy lại khi đổi định nghĩa chỉ tiêu, source object/version, mapping, connector/build có tác động, tham số, quy tắc quyền, currency/rounding hoặc đường refresh. Một lần đạt trên S1 không phải giấy miễn kiểm cho S2 hay cho một service mới.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân / hệ quả trong case | Cách sửa cụ thể |
|---|---|---|
| Chỉ chụp ba ô 1400 EUR | Tổng không đo độ phủ hay giá trị từng khóa, nên mất R04 hoặc bù trừ R02/R05 vẫn lọt | Giữ khóa, số lần xuất hiện, delta dòng và bảng nhóm |
| Chọn bảng SAP xuất ra làm O duy nhất | Chuẩn phụ thuộc đầu ra bị kiểm; E/B có thể sao chép cùng lỗi của S | Tính O từ hợp đồng và nguồn kiểm soát độc lập được phép |
| Lấy U_AB làm chuẩn cho U_A | Trộn hai phạm vi hợp lệ làm ít dòng hơn bị xem là mất dòng | Tạo O riêng mỗi persona và thử đúng danh tính |
| Dùng SUM DISTINCT theo amount | Khử theo giá trị nhập hai giao dịch 250 khác khóa làm một; EUR chỉ còn 1150 | Xét trùng theo khóa, không theo số tiền |
| Bỏ dòng 0 cho dễ nhìn | Nhầm giá trị không với không có dữ liệu; mất R04/D003 dù net vẫn khớp | Phân biệt format hiển thị với sự hiện diện dòng; kiểm tập khóa và bộ đếm |
| Chỉ kiểm net delta bằng 0 | Hai chênh lệch +50 và -50 bù nhau, che hai amount sai | Báo từng khóa, số dòng sai và tổng abs delta theo currency |
| Đổi dấu hoặc currency chỉ ở nhãn | Nhãn không sửa giá trị nền, tạo số sai đơn vị hoặc ý nghĩa | Có mapping xác nhận và phép tính đúng, hoặc từ chối so |
| So số dòng visual với số dòng chứng từ | Trộn grain tổng hợp với chi tiết khiến hai dòng nhóm bị hiểu là mất năm dòng | So cùng grain; dùng lớp chi tiết riêng cho cam kết chi tiết |
| Lọc bỏ ngoại lệ khỏi observed trước so | Sửa đầu vào kiểm thử che dữ liệu thừa hoặc vượt phạm vi | Giữ quan sát có kiểm soát; bộ so không tự sửa đầu vào, dừng thu thêm nếu ngoài quyền |
| Nới tolerance sau khi thấy chênh | Đổi quy tắc chấp nhận theo kết quả biến lỗi chưa giải thích thành đạt | Phê duyệt ngưỡng trước và gắn với đại lượng, đơn vị, cấp so |
| Gắn timestamp mới cho dữ liệu cũ | Nhầm lúc quan sát với checkpoint khiến S1 bị diễn giải thành S2 | Đối chiếu checkpoint nguồn và lần đọc thành công, không chỉ nhãn giờ mới |
| Chọn hai kết quả giống nhau bằng đa số | Hai bên có thể cùng cũ hoặc cùng sai, nên đa số không chứng minh đúng | Quay về manifest, O và khóa tạo khác biệt |
| Ghi PASS khi chưa xác minh identity | Số đúng chưa chứng minh đúng người hoặc đường đọc đã được phép | Chặn cổng ngữ cảnh, xin xác nhận qua đầu mối được phép |
| Coi preview/fixture đạt là production đạt | Suy quá bằng chứng, bỏ kiểm connector, quyền, phiên bản và đường vận hành | Tách kết luận mô phỏng, sandbox và vận hành thật |


## Bài thực hành

Các bài sau dùng fixture S1 và hợp đồng đã nêu. Mỗi bài là một ca độc lập. Hãy viết phép tính và kết luận theo cổng, không chỉ trả một con số.

### Bài 1. Kiểm số và giữ ranh giới tiền tệ

Lập bảng U_A/EUR và U_A/USD gồm số dòng, số chứng từ, tổng dương, tổng âm, net và absolute. Vì sao không báo một số 1460 là tổng NET_DOC_V1 của U_A? Vì sao D001 có hai dòng mà không phải hai chứng từ?

### Bài 2. Ba kết quả giống nhau nhưng cùng thiếu chứng từ

S, E và B đều chỉ có R01/R02/R03/R05/R06/R07. Cả ba báo 1400 EUR và 60 USD. Nêu kết quả so từng bên với O, số dòng/chứng từ bị ảnh hưởng và bằng chứng nào cần ghi trong biên bản. Có được ghi “ba bên nhất quán nên đạt” không?

### Bài 3. Hai giao dịch bằng tiền và hai sai lệch bù nhau

B-01 vẫn đủ bảy khóa U_A nhưng R02 thành 300 EUR, R05 thành 200 EUR. Tính delta từng khóa, net delta và tổng trị tuyệt đối delta EUR. Bảng số kiểm soát của nhóm có thay đổi không? So sánh lỗi này với việc khử R05 vì trùng amount 250 trong dữ liệu gốc.

### Bài 4. Khác phạm vi hay sai dữ liệu

E-01 lấy đúng U_AB còn S-01/B-01 lấy U_A. Viết bốn nhóm expected của E nếu lượt E thực sự được phê duyệt cho U_AB. Sau đó giải thích vì sao không dùng bốn nhóm ấy để bác S-01 hoặc tự lọc file E về A100 rồi nghiệm thu quyền U_A.

### Bài 5. Snapshot, số lẻ và điều kiện chấp nhận

S2 là bản thay thế S1, chỉ R02 đổi từ 250.00 thành 260.00. SAP đọc S2; Excel/BI còn S1. Nêu ngữ cảnh của vấn đề và hai cách tổ chức lượt so hợp lệ. Trong một ca khác vẫn cùng S1, R02 của BI là 250.01. Có được coi cả hai tình huống là “chênh làm tròn dưới 1%” không?

### Bài 6. Đầu ra tổng hợp không phải dữ liệu dòng

BI chỉ cung cấp summarized export hai nhóm U_A đúng bảng mục 3.3; chính sách hiện tại không cho xuất chi tiết. Hợp đồng nghiệm thu yêu cầu chứng minh từng dòng chứng từ. Hãy viết kết luận phù hợp và hai hướng xử lý được phép. Không đề xuất lấy dữ liệu ẩn, mở rộng quyền hoặc giả lập bảy dòng từ hai tổng.

### Bài 7. Từ lỗi quan sát tới quyết định bàn giao

Một lượt thử có E thiếu R04; B đủ khóa nhưng currency của R02 đổi thành USD; S đúng O. Viết biên bản ngắn gồm trạng thái từng bên, lý do không thể dùng một grand total, phần chưa biết và điều kiện chạy lại. Giải thích vì sao không nên sửa chứng từ nguồn hay chỉnh O theo số B để đóng việc.

### Tự đối chiếu bài thực hành

<details>
<summary>Mở lời giải và lập luận Bài 1–7</summary>

**Bài 1:** U_A/EUR có 5 dòng/4 chứng từ, dương 1500, âm -100, net 1400 và absolute 1600 EUR. USD có 2 dòng/2 chứng từ, dương 80, âm -20, net 60 và absolute 100 USD. Hai đơn vị khác nhau không tạo một tổng tiền chung có nghĩa. D001/010 và D001/020 là hai item của cùng khóa chứng từ ERP_A/100/A100/2026/D001; bỏ ITEM mới được khóa chứng từ. Không đếm riêng RID hoặc DOC thiếu phạm vi.

**Bài 2:** Cả ba FAIL độ phủ với O vì thiếu R04/D003/010. Mỗi bên còn 6 dòng/5 chứng từ; nhóm EUR còn 4 dòng/3 chứng từ, trong khi USD không đổi. Ghi đúng khóa thiếu, snapshot/phạm vi và số kiểm soát, đồng thời nêu net không đổi do amount bằng 0. Ba bên khớp nhau không thay so với O; đây là lỗi chung mà chuẩn vòng tròn dễ bỏ qua. Chưa có bằng chứng để nói nguyên nhân do SAP, Excel hay BI.

**Bài 3:** Delta observed−expected: R02 +50 EUR, R05 -50 EUR; net delta 0 và tổng absolute delta 100 EUR. Số dòng, chứng từ, net, dương, âm và absolute amount nhóm đều không đổi, vì cả hai dòng vẫn dương và tổng của chúng vẫn 500. Khử R05 khỏi bộ gốc là lỗi khác: mất một khóa, nhóm EUR còn 4 dòng/3 chứng từ và net 1150. Không dùng một cách “sửa trùng” để chữa ca bù trừ.

**Bài 4:** E/U_AB có A100/EUR 5 dòng/4 chứng từ/1400; A100/USD 2/2/60; B200/EUR 2/2/650; B200/USD 1/1/50. Đó là O cho lượt rộng, không phải chuẩn của U_A. Cần làm lượt E khác theo U_A hoặc căn chỉnh phạm vi được phép của phép so; không lấy dữ liệu rộng đã thu rồi xóa B200 để chứng minh giới hạn quyền. S và B có thể đúng trong ngữ cảnh U_A. Chưa đạt gói ba bên cùng persona nếu chưa có ba đường cùng ngữ cảnh được kiểm.

**Bài 5:** Trước tiên khác checkpoint: chưa là hai amount cùng mốc. Có thể chạy cả ba trên S1 nếu được giữ và được phép, hoặc tạo O_S2 rồi chạy cả ba trên S2; khi đó EUR kỳ vọng 1410 và USD 60. Không union hai snapshot. Ca BI=250.01 trên S1 là sai giá trị 0.01 EUR theo hợp đồng 0 cent dung sai, không cùng loại với checkpoint khác. Không dùng một ngưỡng 1% tự đặt để chấp nhận hai ca.

**Bài 6:** Ghi rằng số nhóm được kiểm có thể đạt mức tổng hợp sau cổng ngữ cảnh, nhưng bằng chứng mức dòng còn thiếu nên chưa đạt cam kết hiện tại. Hướng một là xin chủ dữ liệu cung cấp báo cáo đối chiếu chi tiết tối thiểu qua đường đã được phép, không buộc mở thêm quyền cho tester. Hướng hai là chủ nghiệp vụ phê duyệt thay phạm vi thành bảo đảm tổng hợp và chấp nhận giới hạn còn lại; chưa có phê duyệt thì không tự hạ chuẩn. Không suy ngược các chứng từ duy nhất từ hai số tổng.

**Bài 7:** S đạt so dữ liệu với O trong đúng lượt; E FAIL thiếu R04 dù net khớp; B FAIL thuộc tính CURRENCY của R02, delta tiền dòng này không hợp lệ giữa EUR/USD. B có EUR 1150 và USD 310, không được cộng hai currency để tạo cảm giác cân. Chưa biết bước nào đã làm mất dòng hoặc đổi currency. Chặn nghiệm thu gói, giữ bằng chứng tối thiểu, sửa logic được phép sau điều tra rồi chạy lại các ca chính và hồi quy liên quan. O dựa trên hợp đồng đã phê duyệt và nguồn chuẩn, không được thay để chiều số observed; chứng từ nguồn không phải công cụ vá báo cáo.

</details>

## Câu hỏi tự kiểm tra

1. Ba báo cáo cho cùng tổng khác gì với ba báo cáo đều khớp một oracle độc lập?
2. Vì sao CURRENCY và PERIOD trong fixture được so như thuộc tính, thay vì tùy ý thêm vào khóa sau khi thấy lỗi?
3. Nếu mỗi bên cùng 7 dòng, 6 chứng từ và 1400 EUR/60 USD thì đã đủ bảo đảm từng dòng chưa?
4. Vì sao không tự lọc observed về đúng A100 trước khi kiểm một lượt U_A có dữ liệu B200?
5. Kết quả hai dòng summarized có thể dùng để kết luận điều gì, và chưa kết luận điều gì?
6. Vì sao runtime PASS, đạt kiểm tính toán fixture và đạt ngữ cảnh quyền là ba kết luận khác nhau?
7. Khi connector, phiên bản chỉ tiêu hoặc mốc S1 đổi, bằng chứng cũ còn giá trị ở phạm vi nào?

<details>
<summary>Mở gợi ý trả lời tự kiểm tra</summary>

1. Khớp nhau có thể do cùng sao chép dữ liệu sai hoặc cùng đọc snapshot cũ. Khớp oracle có hợp đồng và dữ kiện độc lập giúp bác lỗi chung; bản thân oracle cũng cần được phê duyệt và kiểm lại.
2. Khóa sáu cột đã xác định cùng một dòng nghiệp vụ trong fixture. So riêng currency/period cho phép chỉ ra thuộc tính của dòng đó bị đổi. Thêm thuộc tính sai vào khóa có thể làm mất khả năng nêu đúng loại lỗi; không thay khóa sau quan sát để né chênh lệch.
3. Chưa. R02/R05 có thể đổi +50/-50, giữ mọi bộ đếm và tổng nhóm nhưng hai amount sai. Cần tập khóa hai chiều, số lần xuất hiện và so giá trị/thuộc tính từng khóa ở mức cam kết.
4. Việc lọc sẽ che bằng chứng thừa phạm vi và không chứng minh nguồn đã giới hạn đúng. Phải giữ kết quả kiểm có kiểm soát, dừng đọc thêm và chuyển đúng đầu mối; không dùng hậu xử lý làm bằng chứng thay quyền tại đường đọc.
5. Có thể so khóa nhóm, amount và số kiểm soát được cung cấp trên cùng ngữ cảnh. Không tái tạo được mọi dòng nguồn hoặc chứng minh mỗi dòng đúng nếu không có lớp bằng chứng chi tiết tương ứng được phép.
6. Mã fixture chỉ kiểm số học và logic đối chiếu trên hằng số. Runtime còn kiểm hành vi sản phẩm với cấu hình thật; quyền cần danh tính/phạm vi và bằng chứng cho đúng đường đọc. Một loại đạt không tự bao hàm hai loại còn lại.
7. Bằng chứng cũ vẫn mô tả đúng lượt, phiên bản và phạm vi cũ nếu được lưu toàn vẹn. Nó không tự chứng nhận thay đổi mới; đánh giá tác động rồi chạy lại các ca liên quan, giữ kết luận mới tách khỏi lịch sử cũ.

</details>

## Checklist nghiệm thu trước khi gửi biên bản

- [ ] Chỉ tiêu có mã/phiên bản, công thức và ý nghĩa amount/dấu được chủ nghiệp vụ xác nhận.
- [ ] Oracle có nguồn dữ kiện độc lập phù hợp, không chỉ sao chép đầu ra SAP đang bị kiểm.
- [ ] Mỗi đường S/E/B có manifest riêng về object/version, mode, nơi chạy và mức thực thi.
- [ ] Danh tính hiệu lực và phạm vi persona của đúng đường đọc đã được xác minh hoặc còn bị chặn rõ ràng.
- [ ] Nguồn/client, năm/kỳ, trạng thái, checkpoint và đơn vị được cố định trước khi so tiền.
- [ ] Khóa dòng/chứng từ và grain nhóm đã được viết ra; không ghép theo amount hoặc caption.
- [ ] Kiểm thiếu/NULL/trùng khóa chạy trước đối chiếu; không gộp hay loại ngoại lệ khỏi observed để làm đẹp kết quả.
- [ ] So tập khóa hai chiều, số lần xuất hiện, thuộc tính và amount trên từng dòng được cam kết.
- [ ] Delta chỉ được tính trên cùng đơn vị; tiền tệ không được cộng hoặc bù chéo.
- [ ] U_A giữ đúng 7 dòng/6 chứng từ, 1400 EUR và 60 USD; dòng 0 R04 còn nguyên.
- [ ] U_AB và các ca đổi kỳ/snapshot có kỳ vọng riêng; không cộng dồn các biến thể.
- [ ] Ca bù trừ R02/R05 thất bại dù tổng khớp; ca trùng và thiếu amount bị chặn đúng cổng.
- [ ] Số dòng visual/bản xuất được đọc theo đúng grain; cam kết chi tiết có đủ bằng chứng được phép.
- [ ] Dung sai, scale và rounding được chốt trước; format hiển thị không thay kiểm giá trị nền.
- [ ] Kết luận tách mô phỏng, sandbox, Desktop và dịch vụ; mục chưa chạy không được ghi runtime PASS.
- [ ] Gói bằng chứng không chứa bí mật hoặc dữ liệu ngoài người nhận được phép; giới hạn, ngoại lệ và điều kiện chạy lại nằm cạnh kết luận.

## 9. Tổng kết

Nghiệm thu NET_DOC_V1 không kết thúc ở việc SAP, Excel và BI cùng hiện 1400 EUR. Nó kết thúc ở một kết luận có thể tái lập: ai đọc bằng đường nào, tập dòng nào thuộc phạm vi, từng khóa và amount có đúng không, tổng nhóm có đúng đơn vị không, phần bằng chứng nào còn thiếu và khi nào cần thử lại.

Trong fixture, bảy dòng U_A tạo 1400 EUR và 60 USD, nhưng mất dòng 0 hoặc đổi hai amount bù nhau vẫn có thể giữ các số tổng ấy. Vì vậy, nền tảng của nghiệm thu đầu-cuối là **hợp đồng chung, oracle độc lập và phép so cùng ngữ cảnh ở đúng mức chi tiết**. Không sửa nguồn, mở rộng quyền, nới dung sai hay thay chuẩn chỉ để ba con số trùng nhau.

## Tài liệu tham khảo

Các nguồn chính thức dưới đây hỗ trợ hành vi sản phẩm được nhắc trong bài. NET_DOC_V1, fixture, persona, snapshot, mã ca, dung sai và quy trình bằng chứng là tình huống học tập tự xây dựng; không phải quy trình kế toán hay biên bản chứng nhận của SAP/Microsoft. Khi dùng thật cần tra đúng sản phẩm, build, giao diện, mode và cấu hình được hỗ trợ.

1. [SAP Learning — Checking the Output of a Calculation View](https://learning.sap.com/courses/developing-data-models-with-sap-hana-cloud/checking-the-output-of-a-calculation-view_c1e23968-e5d7-4e4a-9ed9-3feb6bbb0342): Data Preview, truy vấn tạo kết quả và ngữ cảnh người thực thi; không suy preview thay cho mọi báo cáo người dùng.
2. [SAP Learning — Refreshing Your Table](https://learning.sap.com/courses/creating-workbooks-using-the-sap-analytics-cloud-add-in-for-microsoft-excel/refreshing-your-table_a1c5344d-6674-4392-a56e-80381e54135d): dữ liệu workbook lúc mở và phạm vi refresh trong SAP Analytics Cloud, add-in for Microsoft Excel.
3. [SAP Learning — Working with Variables and Prompts](https://learning.sap.com/courses/creating-workbooks-using-the-sap-analytics-cloud-add-in-for-microsoft-excel/working-with-variables-and-prompts-in-the-sap-analytics-cloud-add-in-for-microsoft-excel_a4486385-f089-4d5c-b4b8-9aa5ae10440e): prompt của workbook/bảng và lựa chọn theo data source của add-in tương ứng.
4. [Microsoft Learn — Import vs. DirectQuery for SAP BW](https://learn.microsoft.com/en-us/power-query/connectors/sap-bw/import-vs-directquery): bản dữ liệu nhập, truy vấn và rủi ro tổng hợp thêm; không áp mọi đặc tính BW cho một nguồn HANA khác.
5. [Microsoft Learn — Implementation details, SAP BW connector](https://learn.microsoft.com/en-us/power-query/connectors/sap-bw/implementation-details): hành vi/giới hạn cần xét khi đối chiếu scale, dấu và tổng tiền.
6. [Microsoft Learn — Export data from a Power BI visualization](https://learn.microsoft.com/en-us/power-bi/visuals/power-bi-visualization-export-data): khác nhau giữa summarized/underlying và điều kiện xuất; bản xuất phải được đọc đúng mức.
7. [Microsoft Learn — Data types in Power Query](https://learn.microsoft.com/en-us/power-query/data-types): kiểu số, tính chính xác và chuyển kiểu theo locale; phân biệt giá trị nền với cách trình bày.
8. [Microsoft Learn — Overview of single sign-on for on-premises data gateways](https://learn.microsoft.com/en-us/power-bi/connect-data/service-gateway-sso-overview): danh tính tương tác/refresh và điều kiện hỗ trợ; không suy từ nhãn SSO hoặc người mở báo cáo.
