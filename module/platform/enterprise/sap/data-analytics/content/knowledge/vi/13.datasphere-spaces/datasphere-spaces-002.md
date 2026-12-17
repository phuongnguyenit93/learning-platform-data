# Thiết kế spaces theo chủ sở hữu và ranh giới dữ liệu

> **Trọng tâm bài học:** Thiết kế space để biết ai chịu trách nhiệm cho dữ liệu, đối tượng nào được đi qua ranh giới và mỗi danh tính được đọc phần nào. **Nguyên tắc cốt lõi:** Một sơ đồ nhiều space chưa chứng minh dữ liệu đã được bảo vệ; phải đối chiếu riêng quyền thao tác, hợp đồng chia sẻ và tập khóa có số tiền đúng phạm vi trên đường tiêu thụ đã được duyệt.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt chủ sở hữu nghiệp vụ, người vận hành và người tiêu thụ để gán trách nhiệm cho từng nhóm đối tượng.
2. Thiết kế danh mục space theo ranh giới tin cậy và vòng đời, giải thích trường hợp cần hoặc không cần tách thêm.
3. Lập hợp đồng liên space với đối tượng, schema, grain, chính sách dòng và dependency được phép.
4. Tách ma trận quyền thao tác khỏi ma trận dòng dữ liệu; nêu giới hạn của bằng chứng trong space nguồn và tại space nhận.
5. Tính và kiểm tập khóa, số chứng từ và tiền theo currency cho U_A/U_AB; phát hiện thiếu dòng 0, vượt phạm vi và join nhân dòng.
6. Lập kết luận nghiệm thu có ngoại lệ, người chịu trách nhiệm và điều kiện kiểm lại khi đổi role, hợp đồng hoặc chủ sở hữu.

## 1. Bài toán cần giải quyết

Một nhóm tài chính muốn dùng dữ liệu chứng từ SAP cho báo cáo quản trị. Nhóm tích hợp cần kiểm tra đầu vào; người làm báo cáo chỉ cần dữ liệu chuẩn hóa; người xem thuộc công ty A100 không được đọc số liệu B200. Bộ phận quản trị tổ chức lại chịu trách nhiệm cho mã trung tâm chi phí và tên hiển thị. Đưa tất cả vào một space rồi chia thư mục theo phòng ban không giải quyết được các khác biệt này.

Trong module **SAP Data Analytics**, sản phẩm của bài là **bản thiết kế ranh giới có thể nghiệm thu bằng số liệu**, không phải danh sách space càng dài càng tốt. Người học cần tạo được:

- Bản đồ chủ sở hữu nghiệp vụ, người vận hành và người tiêu thụ của từng nhóm đối tượng.
- Danh mục space cùng lý do tách hoặc giữ chung.
- Hợp đồng chia sẻ chỉ rõ nguồn, đích, đối tượng, cột, grain, phạm vi và vòng đời.
- Ma trận quyền thao tác tách khỏi ma trận dòng dữ liệu được đọc.
- Bộ số kiểm soát và ca cho phép/cấm chứng minh thiết kế đáp ứng yêu cầu.

Bài chỉ dùng mô hình và dữ liệu tổng hợp. Tên space, đối tượng, danh tính, chứng từ, chính sách và số tiền bên dưới đều do tình huống học tập quy định. Không phải cấu hình có sẵn trong SAP, không phải tên bảng ERP tiêu chuẩn. Mã JavaScript chỉ tính trên hằng số cục bộ; không kết nối Datasphere, tạo space, cấp quyền, triển khai view, chia sẻ đối tượng hoặc xuất dữ liệu thật.

Sau bài học, người học phải giải thích được vì sao một kỹ sư có thể làm việc trong space dữ liệu gốc, trong khi một modeler báo cáo chỉ nên ở space nhận đầu ra đã kiểm soát. Cùng lúc, phải chứng minh rằng việc tách space không làm mất chứng từ, nhân dòng khi ghép tên hoặc trộn tiền tệ.

## 2. Space không thay thế mọi loại ranh giới

### 2.1. Không gian làm việc, quyền thao tác và tập dòng là ba câu hỏi

Theo [SAP Learning — Outlining Spaces](https://learning.sap.com/courses/exploring-sap-datasphere-1/outlining-spaces_d111e8ef-ddc6-4dd4-91ac-4bcbced48ba2), space là môi trường làm việc ảo được bảo vệ, tổ chức đối tượng, tài nguyên và kết nối. Thành viên làm việc theo scoped role; cùng một người có thể có vai trò khác nhau ở hai space. Dữ liệu muốn dùng ngoài space phải đi qua cơ chế chia sẻ hoặc tiêu thụ phù hợp. Khái niệm đó không đồng nghĩa mỗi space là một máy chủ hay một tenant vật lý độc lập.

Trong thiết kế, hãy tách các câu hỏi sau:

| Câu hỏi | Quyết định cần ghi | Bằng chứng của tình huống |
|---|---|---|
| Ai được làm việc với đối tượng trong space? | Thành viên và phạm vi thao tác đã phê duyệt | Người làm báo cáo không có nhiệm vụ trong FIN_DATA |
| Ai được đọc dòng nào ở đầu ra? | Quy tắc dữ liệu theo danh tính và thuộc tính | U_A chỉ được A100; U_AB được A100/B200 |
| Ai được thay đổi định nghĩa hoặc chính sách? | Người chịu trách nhiệm và luồng phê duyệt | Chủ dữ liệu duyệt phạm vi; người vận hành không tự mở rộng |
| Đối tượng đi qua ranh giới bằng đường nào? | Chia sẻ liên space hay giao diện tiêu thụ cụ thể | FIN_DATA chia sẻ protected view sang FIN_REPORT |
| Bản sao đã lưu nằm ở đâu? | Quyền, hạn lưu và điều kiện phân phối riêng | Bản xuất không tự an toàn vì nguồn dùng DAC |

Không dùng tên space, thư mục, tên báo cáo hoặc slicer làm bằng chứng cho giới hạn dòng. Những yếu tố đó có thể giúp tổ chức và lựa chọn dữ liệu, nhưng kiểm soát truy cập cần được xác nhận trên đúng đường đọc.

### 2.2. Chủ sở hữu dữ liệu khác người có quyền quản trị

Trong bài, **chủ sở hữu nghiệp vụ** quyết định ý nghĩa, chất lượng chấp nhận và phạm vi sử dụng. **Người vận hành kỹ thuật** chịu trách nhiệm triển khai và duy trì cấu hình đã được duyệt. **Người tiêu thụ** sử dụng sản phẩm trong hợp đồng. Đây là cách tổ chức của tình huống, không phải ba tên role chuẩn cần tìm trong giao diện SAP.

Một người có thể kiêm nhiệm, nhưng hồ sơ vẫn tách các quyết định. Nếu cùng một nhóm vừa nạp dữ liệu vừa làm mô hình, có thể giữ chung một space khi ranh giới tin cậy tương đương. Nếu nhóm báo cáo không được xem nguồn thô thì không thêm họ vào space nguồn chỉ để tiện chọn bảng.

### 2.3. Giới hạn quan trọng của data access control

[Securing Data with Data Access Controls](https://help.sap.com/docs/SAP_DATASPHERE/d0ecd6f297ac40249072a44df0549c1a/a032e51c730147c7a1fcac125b4cfe14.html) mô tả DAC và cảnh báo giới hạn bảo vệ trong space tạo view. Bài vì thế không đặt người chỉ được A100 vào FIN_DATA có nguồn thô; không thử vượt kiểm soát.

Thiết kế dùng **SAP HANA Database**. Theo tài liệu trên, DAC không hỗ trợ file spaces dùng SAP HANA Data Lake Files.

## 3. Thiết kế theo trách nhiệm trước, đặt tên sau

### 3.1. Bảng trách nhiệm của bài toán

| Nhóm dữ liệu hoặc quyết định | Chủ sở hữu nghiệp vụ | Người vận hành trong mô hình | Người dùng hợp lệ |
|---|---|---|---|
| Chứng từ và quy tắc số tiền | Tài chính | Nhóm tích hợp tài chính được tin cậy | Nhóm nguồn và người nhận đầu ra theo phạm vi |
| Ánh xạ người dùng–công ty | Chủ chính sách truy cập tài chính | Nhóm duy trì chính sách được chỉ định | Chỉ người vận hành cần dùng chính sách |
| Mã, tên trung tâm chi phí | Quản trị dữ liệu tổ chức | Nhóm master data | Người đọc các thành viên được chia sẻ |
| Báo cáo quản trị và chỉ tiêu công bố | Chủ báo cáo tài chính | Nhóm mô hình báo cáo | U_A, U_AB theo chính sách riêng |
| Phê duyệt bổ sung công ty | Chủ chính sách và chủ dữ liệu | Người có thẩm quyền thực hiện sau phê duyệt | Không giao cho người xem tự quyết định |

Một lỗi thiết kế phổ biến là viết “IT sở hữu tất cả”. IT có thể vận hành, nhưng khi A100 thiếu một chứng từ hoặc một người cần B200, vẫn phải biết ai có quyền xác nhận dữ kiện và quyết định phạm vi. Nếu thiếu đầu mối đó, vấn đề không được giải bằng cách thêm một space mới.

### 3.2. Bốn space của phương án học tập

| Space dự kiến | Chứa gì | Không chứa hoặc không cho làm gì | Lý do có ranh giới |
|---|---|---|---|
| FIN_POLICY | Bảng ánh xạ danh tính–công ty và hồ sơ chính sách | Không nhận chứng từ, không làm báo cáo doanh thu | Người duy trì phạm vi không cần quản lý pipeline tiền |
| FIN_DATA | Đầu vào chứng từ, chuẩn hóa, kiểm chất lượng và view đầu ra đã gắn kiểm soát | Không cho nhóm modeler báo cáo làm thành viên nguồn thô | Nhóm tích hợp xử lý dữ liệu rộng; người nhận chỉ cần đầu ra bảo vệ |
| ORG_REF | Mã và mô tả tổ chức thuộc trách nhiệm master data | Không nhận fact tài chính hoặc quyền công ty của người xem | Chu kỳ sửa tên/mã khác chu kỳ nạp chứng từ |
| FIN_REPORT | View dùng đầu ra được chia sẻ, mô hình phân tích và hồ sơ báo cáo | Không tạo kết nối riêng để lấy lại nguồn thô, không duy trì bản sao chính sách riêng | Nhóm báo cáo tái sử dụng hợp đồng, không chiếm quyền sửa nguồn |

Tên viết hoa ở đây là quy ước của bài. Hệ thống thật phải kiểm tên và giới hạn của phiên bản trước khi tạo. Không cần đưa tên người, địa chỉ thư hoặc bí mật kết nối vào ID space.

**Vì sao không tách inbound và harmonization thành hai space trong bài?** Hai phần cùng chủ sở hữu, cùng nhóm kỹ thuật được phép xem phạm vi rộng và cùng lịch thay đổi. Tách thêm chưa tạo ranh giới trách nhiệm cần thiết. Nếu đơn vị có nhóm nạp chỉ được vận hành mà không được đọc dữ liệu nghiệp vụ, hoặc hai phần có yêu cầu cô lập khác, phải thiết kế lại quyền và vị trí xử lý, không dùng kết luận này như mẫu chung.

**Vì sao không tạo một space cho mỗi người xem?** U_A và U_AB tiêu thụ cùng định nghĩa chỉ tiêu, chỉ khác phạm vi công ty. Bài biểu diễn khác biệt đó bằng chính sách dòng tại đầu ra đã kiểm soát. Nhân bản toàn bộ mô hình theo người làm tăng số nơi có thể lệch công thức và mốc dữ liệu mà chưa chứng minh thêm khả năng bảo vệ.

### 3.3. Ba tiêu chí để đề xuất tách thêm

1. **Khác ranh giới tin cậy:** người cần làm mô hình ở đầu ra không được xem nguồn thô hoặc sửa chính sách.
2. **Khác người chịu trách nhiệm:** thay đổi định nghĩa, chất lượng hoặc truy cập cần người duyệt khác.
3. **Khác vòng đời đáng kể:** phiên bản, điều kiện lưu giữ hoặc cửa nghiệm thu cần được vận hành độc lập.

Tài nguyên và workload là thông tin bổ sung cần ghi, nhưng bài không phân bổ dung lượng hay chọn ưu tiên chạy. Không gọi tách space là bảo đảm hiệu năng hoặc cư trú dữ liệu nếu chưa có chứng cứ cho triển khai cụ thể.

## 4. Vẽ luồng chia sẻ và điểm thực thi trách nhiệm

```mermaid
flowchart TD
    P["FIN_POLICY: chính sách công ty đã duyệt"] --> PV["FIN_DATA: view cục bộ bọc chính sách nhận chia sẻ"]
    R["Nguồn chứng từ tổng hợp S1"] --> D["FIN_DATA: chuẩn hóa và kiểm khóa"]
    PV --> C["FIN_DATA: protected view theo công ty"]
    D --> C
    C --> S["FIN_REPORT: đối tượng nhận chia sẻ"]
    O["ORG_REF: mã và text tối thiểu"] --> T["FIN_REPORT: text vi đúng khóa"]
    S --> J["Ghép trái giữ từng khóa fact"]
    T --> J
    J --> M["Mô hình báo cáo đúng currency và phạm vi"]
    M --> U["Hai lượt đọc U_A và U_AB tách biệt"]
    U --> E["So khóa, tiền và ngoại lệ với kỳ vọng độc lập"]
```

Mũi tên là quan hệ thiết kế cần được phê duyệt, không phải lệnh thực hiện. Không có đường FIN_REPORT đọc bảng thô trong FIN_DATA; không có đường báo cáo sửa FIN_POLICY; không chia sẻ cả space như một gói không phân biệt đối tượng.

Theo [SAP Help về DAC](https://help.sap.com/docs/SAP_DATASPHERE/d0ecd6f297ac40249072a44df0549c1a/a032e51c730147c7a1fcac125b4cfe14.html), đối tượng chính sách nhận chia sẻ cần view bọc cục bộ trước khi làm permissions entity. Trong bài, view đó thuộc FIN_DATA. Không thay DAC bằng join chính sách tại FIN_REPORT.

## 5. Fixture để chứng minh ranh giới bằng dữ liệu

### 5.1. Hợp đồng tham chiếu

Toàn bộ bảng sau là tổng hợp, tên trường là tên học tập. Dữ liệu gốc có 14 dòng, một dòng là một item chứng từ. Mọi dòng cùng `SOURCE=SIM`, `CLIENT=100`; các trường này vẫn thuộc khóa, không được bỏ khi triển khai phép kiểm.

- Khóa dòng: SOURCE, CLIENT, COMPANY, FYEAR, DOC, ITEM.
- Khóa chứng từ: SOURCE, CLIENT, COMPANY, FYEAR, DOC.
- Lát nghiệp vụ: FYEAR 2026, PERIOD 011, STATE POSTED, SNAPSHOT S1.
- Tiền: AMOUNT có dấu, giữ CURRENCY; không thực hiện quy đổi.
- Phạm vi hợp đồng chia sẻ tài chính cho bài: chỉ công ty A100/B200.
- Danh tính học tập U_A, U_AB, U_NONE và M_REPORT không phải ID để nhập trực tiếp vào tenant. Khi triển khai, người phụ trách phải ánh xạ đúng định danh của hệ thống danh tính được dùng.

Cùng một mã DOC ở hai công ty hoặc hai năm không phải cùng chứng từ. SNAPSHOT trong bảng chỉ biểu diễn phiên bản dữ liệu của bài; không cho phép cùng một khóa xuất hiện hai phiên bản trong đầu ra đã chốt S1.

| LINE | COMPANY | FYEAR | PERIOD | DOC | ITEM | COST_CENTER | CURRENCY | AMOUNT | STATE | SNAPSHOT |
|---|---|---:|---|---|---|---|---|---:|---|---|
| L01 | A100 | 2026 | 011 | D101 | 10 | CC10 | USD | 1000 | POSTED | S1 |
| L02 | A100 | 2026 | 011 | D101 | 20 | CC20 | USD | 200 | POSTED | S1 |
| L03 | A100 | 2026 | 011 | D102 | 10 | CC10 | USD | -100 | POSTED | S1 |
| L04 | A100 | 2026 | 011 | D103 | 10 | CC30 | USD | 0 | POSTED | S1 |
| L05 | A100 | 2026 | 011 | D104 | 10 | CC20 | EUR | 80 | POSTED | S1 |
| L06 | B200 | 2026 | 011 | D101 | 10 | CC10 | USD | 600 | POSTED | S1 |
| L07 | B200 | 2026 | 011 | D201 | 10 | CC40 | USD | -50 | POSTED | S1 |
| L08 | B200 | 2026 | 011 | D202 | 10 | CC40 | EUR | 120 | POSTED | S1 |
| L09 | C300 | 2026 | 011 | D301 | 10 | CC50 | USD | 900 | POSTED | S1 |
| L10 | A100 | 2026 | 012 | D105 | 10 | CC10 | USD | 300 | POSTED | S1 |
| L11 | A100 | 2026 | 011 | D106 | 10 | CC10 | USD | 400 | DRAFT | S1 |
| L12 | A100 | 2025 | 011 | D101 | 10 | CC10 | USD | 700 | POSTED | S1 |
| L13 | B200 | 2026 | 011 | D203 | 10 | CC40 | USD | 150 | POSTED | S2 |
| L14 | B200 | 2026 | 011 | D204 | 10 | CC99 | USD | 25 | POSTED | S1 |

Dòng L09 cố ý thỏa lát nghiệp vụ nhưng ngoài phạm vi công ty cho FIN_REPORT. L10–L13 lần lượt giúp phát hiện trộn kỳ, trạng thái, năm và snapshot. Không gộp chúng thành một nguyên nhân “do quyền”: các lỗi đó thuộc các điều kiện hợp đồng khác nhau.

### 5.2. Chính sách dòng đã được phê duyệt cho tình huống

| Danh tính mô phỏng | Công ty được phép | Mục đích kiểm |
|---|---|---|
| U_A | A100 | Người xem phạm vi hẹp |
| U_AB | A100 và B200 | Người xem phạm vi rộng đã được duyệt |
| U_NONE | Không có | Có đường vào sản phẩm thử nhưng không có dòng hợp lệ |
| M_REPORT | A100 | Modeler trong FIN_REPORT, không phải modeler trong FIN_DATA |

Chính sách không tự cấp quyền mở ứng dụng hoặc đọc đối tượng. U_NONE được dùng để kiểm “đọc được sản phẩm nhưng không có dòng theo chính sách” trong mô phỏng. Một tài khoản không có quyền đối tượng có thể nhận lỗi truy cập, đó là trường hợp khác. Không hứa hệ thống nào cũng trả cùng một thông báo hoặc cùng dạng kết quả rỗng.

Quy tắc của bài là một danh tính–công ty chỉ có một ánh xạ hiệu lực; không có wildcard, không cho NULL có nghĩa “mọi công ty”. Thay đổi phạm vi là thay đổi chính sách cần phê duyệt, không phải cách chỉnh cho hai tổng bằng nhau.

### 5.3. Bộ số kỳ vọng

Sau lọc nghiệp vụ, còn L01–L09 và L14: 10 dòng, trong đó C300 chưa được đi qua hợp đồng FIN_REPORT. Sau phạm vi A100/B200 và chính sách riêng:

| Persona | Khóa dòng kỳ vọng | Số dòng | Số chứng từ đầy đủ | USD | EUR |
|---|---|---:|---:|---:|---:|
| U_A | L01–L05 | 5 | 4 | 1100 | 80 |
| U_AB | L01–L08 và L14 | 9 | 8 | 1675 | 200 |
| U_NONE | Tập rỗng | 0 | 0 | Không có nhóm | Không có nhóm |
| M_REPORT | L01–L05 | 5 | 4 | 1100 | 80 |

B200 giải thích phần chênh U_AB so với U_A bằng đúng L06/L07/L08/L14: USD `600 - 50 + 25 = 575`, EUR `120`. Không cộng 575 và 120 thành một số tiền chênh có ý nghĩa. Vùng chung A100 phải khớp từng khóa và giá trị, không chỉ khớp hai ô tổng.

Các kiểm soát dấu bổ sung:

| Phạm vi và tiền tệ | Dòng | Dương | Âm | Ròng | Trị tuyệt đối |
|---|---:|---:|---:|---:|---:|
| U_A / USD | 4 | 1200 | -100 | 1100 | 1300 |
| U_A / EUR | 1 | 80 | 0 | 80 | 80 |
| U_AB / USD | 7 | 1825 | -150 | 1675 | 1975 |
| U_AB / EUR | 2 | 200 | 0 | 200 | 200 |

Dòng bằng không L04 vẫn là một chứng từ hợp lệ cần giữ. Mất nó không làm đổi tổng tiền, nhưng làm sai độ phủ dữ liệu. Tập rỗng không được diễn giải thành đã đọc một khoản tiền bằng không.

### 5.4. Text tối thiểu từ ORG_REF

Tất cả dòng text cùng SOURCE/CLIENT như fact. Khóa mô tả gồm SOURCE, CLIENT, COMPANY, COST_CENTER, LANG. Bài chưa dùng hiệu lực thời gian của text; nếu nguồn thật có, hợp đồng phải bổ sung ngày chốt và quy tắc duy nhất tương ứng.

| COMPANY | COST_CENTER | LANG | CENTER_TEXT |
|---|---|---|---|
| A100 | CC10 | vi | Bán hàng |
| A100 | CC20 | vi | Hỗ trợ |
| A100 | CC30 | vi | Chưa phân bổ |
| B200 | CC10 | vi | Bán hàng |
| B200 | CC40 | vi | Hỗ trợ |
| A100 | CC10 | en | Sales |
| A100 | CC20 | en | Support |

Không có text B200/CC99. Kết quả đúng của U_AB giữ L14 với nhãn NULL và cờ `MISSING_TEXT`; tổng 25 USD của dòng này không biến mất. Hai thành viên cùng tên “Hỗ trợ” vẫn khác khóa. Trong sản phẩm thật có hierarchy hoặc value help, cần ghi chúng như dependency riêng; bảng text ở đây không giả làm một hierarchy đầy đủ.

## 6. Hợp đồng cho từng mũi tên, không chia sẻ cả vùng thô

### 6.1. Ba hợp đồng đầu ra của phương án

| Mã hợp đồng | Từ → đến | Đối tượng học tập | Grain và phạm vi | Người quyết định thay đổi |
|---|---|---|---|---|
| C-POL-01 | FIN_POLICY → FIN_DATA | T_USER_COMPANY | Một dòng/danh tính/công ty có hiệu lực; chỉ phục vụ chính sách | Chủ chính sách tài chính |
| C-FIN-01 | FIN_DATA → FIN_REPORT | V_FIN_ITEM_SEC | Một item chứng từ; lát S1/2026/011/POSTED của A100/B200, còn chịu chính sách từng người | Chủ dữ liệu tài chính |
| C-ORG-01 | ORG_REF → FIN_REPORT | V_CENTER_TEXT | Một text/khóa/ngôn ngữ; chỉ bộ mã cần cho A100/B200 | Chủ master data tổ chức |

C-POL-01 không đi tiếp sang FIN_REPORT. C-FIN-01 không phải bảng thô và không được thay bằng bảng thô chỉ vì có cùng cột số tiền. C-ORG-01 không chứa fact hoặc danh tính người xem. Danh mục text A100/B200 được duyệt cho nhóm báo cáo trong bài; thấy tên B200 không đồng nghĩa có quyền đọc fact B200. Không mặc định thêm thành viên của space đích vào space nguồn.

Theo [Sharing Entities and Task Chains to Other Spaces](https://help.sap.com/docs/SAP_DATASPHERE/be5967d099974c69b77f4549425ca4c0/64b318f8afd74bb78467cf56eb44294f.html?locale=en-US&state=PRODUCTION&version=cloud), chia sẻ là khả năng của những loại đối tượng được hỗ trợ, và đối tượng ngữ nghĩa có thể cần các associated entity như text, hierarchy, value help. Bài dùng view làm hợp đồng; không khẳng định mọi loại đối tượng, đặc biệt analytic model, đều được chia sẻ liên space bằng cùng cơ chế. Kiểm loại đối tượng và phiên bản hiện hành trước khi triển khai.

### 6.2. Nội dung hợp đồng C-FIN-01 đã điền

```text
CONTRACT: C-FIN-01 / V1
PROVIDER: FIN_DATA / V_FIN_ITEM_SEC
CONSUMER: FIN_REPORT / V_REPORT_ITEM
BUSINESS_OWNER: Chủ dữ liệu tài chính
TECHNICAL_OPERATOR: Nhóm tích hợp tài chính được ủy quyền
PURPOSE: Đối chiếu chứng từ và báo cáo quản trị theo phạm vi người xem
GRAIN: Một item chứng từ
KEY: SOURCE, CLIENT, COMPANY, FYEAR, DOC, ITEM
COLUMNS: KEY, PERIOD, COST_CENTER, CURRENCY, AMOUNT, SNAPSHOT
FIXTURE_SLICE: S1, FYEAR 2026, PERIOD 011, POSTED
PRODUCT_SCOPE: A100, B200
ROW_POLICY: Theo danh tính hiệu lực đã duyệt, không theo slicer
NOT_INCLUDED: Trường ghi chú tự do nội bộ, dữ liệu C300, bảng raw, chính sách người dùng
INVARIANTS: Khóa duy nhất; amount có dấu; giữ dòng 0; currency đi cùng amount
DEPENDENCIES: Chính sách C-POL-01; text C-ORG-01 được ghép riêng ở đích
EVIDENCE: Phiên bản, lát dữ liệu, persona, tập khóa, bộ số và ngoại lệ
RUNTIME_STATUS: Chưa triển khai, chưa chạy Datasphere
CHANGE_RULE: Thay key, grain, nghĩa amount, phạm vi hoặc policy phải đánh giá tác động
```

Lát dữ liệu cố định để bài có số chuẩn, không phải khuyến nghị hard-code mọi kỳ vào một view sản xuất. Với sản phẩm cho nhiều kỳ, hợp đồng phải nêu kỳ nào là biến truy vấn, phạm vi nào là chính sách cố định và hai phần tương tác ra sao. Chọn kỳ 011 không được trở thành cơ chế thay quyền công ty.

### 6.3. Cột được chia sẻ là một quyết định độc lập

C-FIN-01 cho phép phân tích theo trung tâm chi phí và truy vết chứng từ. Nó không cần các cột ghi chú nội bộ hoặc nội dung tự do không có mục đích sử dụng. Không chỉ ẩn cột trên báo cáo rồi vẫn phân phối trong đối tượng nhận chia sẻ. Người rà soát cần so **schema đầu ra hợp đồng** và **các cột thực sự đi qua ranh giới**, kể cả khi màn hình không hiển thị.

Ngược lại, xóa COMPANY hoặc CURRENCY để “giảm nhạy cảm” có thể phá khóa và ý nghĩa tiền. Nếu không được chuyển một cột cần thiết để giữ ngữ nghĩa, phải thay cấp tổng hợp hoặc thu hẹp sản phẩm với chủ dữ liệu, không giữ cùng tên chỉ tiêu rồi bỏ mất căn cứ đối chiếu.

## 7. Hai ma trận quyền cần nghiệm thu riêng

### 7.1. Ma trận thao tác thiết kế

Các nhãn dưới đây là trách nhiệm dự kiến, **không phải danh sách quyền kỹ thuật đã cấp**. Người quản trị phải ánh xạ sang role/privilege của phiên bản đang dùng và kiểm tổng quyền hiệu lực từ mọi vai trò.

| Persona/nhóm | FIN_POLICY | FIN_DATA | ORG_REF | FIN_REPORT |
|---|---|---|---|---|
| Người duy trì chính sách được phê duyệt | Duy trì ánh xạ theo quy trình | Không làm mô hình fact vì vai trò này | Không nhiệm vụ | Không nhiệm vụ |
| Kỹ sư nguồn tài chính được tin cậy | Chỉ nhận đầu ra chính sách qua hợp đồng | Chuẩn hóa và duy trì sản phẩm đầu ra | Không sửa nguồn text | Không cần quyền quản trị báo cáo |
| Người duy trì master data | Không nhiệm vụ | Không nhiệm vụ | Duy trì mã/text và hợp đồng | Không sửa fact báo cáo |
| M_REPORT | Không nhiệm vụ | Không là thành viên nguồn thô | Không là thành viên chỉ để sửa text | Làm mô hình từ đối tượng nhận chia sẻ |
| U_A, U_AB | Không nhiệm vụ | Không nhiệm vụ | Không nhiệm vụ | Chỉ tiêu thụ đầu ra theo đường được duyệt |
| Người rà soát | Bằng chứng chính sách tối thiểu nếu được phép | Bằng chứng do người có thẩm quyền cung cấp | Bằng chứng dependency | Đọc kết quả theo persona thử được duyệt |

[Create a Scoped Role to Assign Privileges to Users in Spaces](https://help.sap.com/docs/SAP_DATASPHERE/9f804b8efa8043539289f42f372c4862/b5c4e0b6c462414783ebbfc053815521.html?locale=en-US) giải thích scoped role kế thừa nhóm scoped privileges và áp dụng cho người dùng trong các space được gán. Vì vậy “cùng người có role Modeler” chưa đủ mô tả quyền; phải kèm space áp dụng. Bài không cung cấp lệnh cấp hoặc chỉnh role.

[Privileges and Permissions](https://help.sap.com/docs/SAP_DATASPHERE/9f804b8efa8043539289f42f372c4862/d7350c6823a14733a7a5727bad8371aa.html) phân biệt quyền xem đối tượng, quyền đọc dữ liệu đầu ra và quyền khác. Quyền toàn cục cũng cần được xét, không chỉ những dòng scoped role nhìn thấy trong ma trận dự kiến. Không dùng tài khoản quản trị để chứng minh trải nghiệm hạn quyền của U_A.

### 7.2. Ma trận dòng ở đúng đường tiêu thụ

| Persona | Đường đọc dự kiến | A100 | B200 | C300 | DRAFT/S2/ngoài kỳ |
|---|---|---|---|---|---|
| U_A | Đầu ra FIN_REPORT đã được duyệt | Cho phép L01–L05 | Không có dòng | Không có dòng | Không thuộc lát kiểm |
| U_AB | Cùng đầu ra và cùng S1 | Cho phép L01–L05 | Cho phép L06–L08/L14 | Không có dòng | Không thuộc lát kiểm |
| U_NONE | Đầu ra mô phỏng, đã tách điều kiện quyền đối tượng | Không có dòng | Không có dòng | Không có dòng | Không thuộc lát kiểm |
| M_REPORT | Preview đầu ra nhận chia sẻ trong FIN_REPORT | Cho phép L01–L05 | Không có dòng | Không có dòng | Không thuộc lát kiểm |

Kết quả của M_REPORT chỉ được diễn giải cho đúng ranh giới FIN_REPORT. Không suy rằng cùng người sẽ bị giới hạn tương tự nếu sau đó được gán một vai trò rộng ở FIN_DATA. Thay đổi thành viên, role, đường đọc hoặc cách dùng bản sao phải kích hoạt đánh giá lại.

## 8. Kiểm logic bằng một oracle cục bộ

Oracle dưới đây thể hiện hợp đồng của fixture, **không triển khai hoặc chứng nhận DAC của SAP**. Hàm chọn dòng dựa trên một bảng chính sách học tập chỉ tạo expected; kết quả runtime phải được thu độc lập từ đường đọc đã được phê duyệt. Không dùng cùng một bảng kết quả quan sát để vừa sinh expected vừa tuyên bố đối chiếu đạt.

Mã không dùng thư viện ngoài, mạng, tệp hay biến môi trường. Có thể chạy trong JavaScript cục bộ. Các ca lỗi là bản sao mảng tổng hợp, không phải hướng dẫn sửa dữ liệu nguồn.

```javascript
const rows = [
  ["L01","A100",2026,"011","D101","10","CC10","USD",1000,"POSTED","S1"],
  ["L02","A100",2026,"011","D101","20","CC20","USD",200,"POSTED","S1"],
  ["L03","A100",2026,"011","D102","10","CC10","USD",-100,"POSTED","S1"],
  ["L04","A100",2026,"011","D103","10","CC30","USD",0,"POSTED","S1"],
  ["L05","A100",2026,"011","D104","10","CC20","EUR",80,"POSTED","S1"],
  ["L06","B200",2026,"011","D101","10","CC10","USD",600,"POSTED","S1"],
  ["L07","B200",2026,"011","D201","10","CC40","USD",-50,"POSTED","S1"],
  ["L08","B200",2026,"011","D202","10","CC40","EUR",120,"POSTED","S1"],
  ["L09","C300",2026,"011","D301","10","CC50","USD",900,"POSTED","S1"],
  ["L10","A100",2026,"012","D105","10","CC10","USD",300,"POSTED","S1"],
  ["L11","A100",2026,"011","D106","10","CC10","USD",400,"DRAFT","S1"],
  ["L12","A100",2025,"011","D101","10","CC10","USD",700,"POSTED","S1"],
  ["L13","B200",2026,"011","D203","10","CC40","USD",150,"POSTED","S2"],
  ["L14","B200",2026,"011","D204","10","CC99","USD",25,"POSTED","S1"]
].map(([line,company,year,period,doc,item,cc,currency,amount,state,snapshot]) =>
  ({source:"SIM",client:"100",line,company,year,period,doc,item,cc,currency,amount,state,snapshot}));
const policy = {U_A:["A100"],U_AB:["A100","B200"],U_NONE:[],M_REPORT:["A100"]};
const expectedLines = {
  U_A:["L01","L02","L03","L04","L05"],
  U_AB:["L01","L02","L03","L04","L05","L06","L07","L08","L14"],
  U_NONE:[], M_REPORT:["L01","L02","L03","L04","L05"]
};
const inSlice = r => r.year===2026 && r.period==="011" &&
  r.state==="POSTED" && r.snapshot==="S1";
const product = rows.filter(r => inSlice(r) && ["A100","B200"].includes(r.company));
const expected = user => product.filter(r => (policy[user]||[]).includes(r.company));
const key = r => JSON.stringify([r.source,r.client,r.company,r.year,r.doc,r.item]);
const docKey = r => JSON.stringify([r.source,r.client,r.company,r.year,r.doc]);
const assert = (ok,label) => { if(!ok) throw new Error(label); };
function control(a) {
  const groups = {};
  for(const r of a) {
    const g=groups[r.currency]||(groups[r.currency]={n:0,known:0,net:0,pos:0,neg:0,abs:0});
    g.n++;
    if(r.amount!==null) { g.known++; g.net+=r.amount; g.pos+=Math.max(0,r.amount);
      g.neg+=Math.min(0,r.amount); g.abs+=Math.abs(r.amount); }
  }
  return {rows:a.length,keys:new Set(a.map(key)).size,
    docs:new Set(a.map(docKey)).size,groups};
}
function compare(exp,actual) {
  const e=new Map(exp.map(r=>[key(r),r]));
  const buckets=new Map();
  for(const r of actual) { const k=key(r); if(!buckets.has(k)) buckets.set(k,[]); buckets.get(k).push(r); }
  const missing=[...e.keys()].filter(k=>!buckets.has(k));
  const extra=[...buckets.keys()].filter(k=>!e.has(k));
  const duplicate=[...buckets.keys()].filter(k=>buckets.get(k).length!==1);
  const changed=[],deltaByCurrency={}; let notComparable=0;
  for(const [k,r] of e) {
    const b=buckets.get(k);
    if(!b || b.length!==1) continue;
    const t=b[0];
    if(r.currency!==t.currency || r.amount===null || t.amount===null) {
      notComparable++; changed.push(k); continue;
    }
    const delta=t.amount-r.amount;
    if(delta!==0 || r.cc!==t.cc || r.period!==t.period || r.state!==t.state || r.snapshot!==t.snapshot)
      changed.push(k);
    const g=deltaByCurrency[r.currency]||(deltaByCurrency[r.currency]={signed:0,absolute:0});
    g.signed+=delta; g.absolute+=Math.abs(delta);
  }
  return {missing:missing.length,extra:extra.length,duplicate:duplicate.length,
    changed:changed.length,notComparable,deltaByCurrency};
}
const texts=[
  ["A100","CC10","vi","Bán hàng"],["A100","CC20","vi","Hỗ trợ"],
  ["A100","CC30","vi","Chưa phân bổ"],["B200","CC10","vi","Bán hàng"],
  ["B200","CC40","vi","Hỗ trợ"],["A100","CC10","en","Sales"],
  ["A100","CC20","en","Support"]
].map(([company,cc,lang,text])=>({source:"SIM",client:"100",company,cc,lang,text}));
function enrich(a,mode="correct") {
  return a.flatMap(r=>{
    const m=texts.filter(t=>t.source===r.source && t.client===r.client && t.cc===r.cc &&
      (mode==="noCompany" || t.company===r.company) && (mode==="noLanguage" || t.lang==="vi"));
    return m.length ? m.map(t=>({...r,text:t.text,textState:"MATCH"})) :
      [{...r,text:null,textState:"MISSING_TEXT"}];
  });
}
for(const u of Object.keys(policy)) {
  const a=expected(u);
  assert(JSON.stringify(a.map(r=>r.line))===JSON.stringify(expectedLines[u]),u+" lines");
  assert(control(a).rows===control(a).keys,u+" unique keys");
}
const a=expected("U_A"),ab=expected("U_AB");
assert(control(a).docs===4 && control(a).groups.USD.net===1100 && control(a).groups.EUR.net===80,"A control");
assert(control(ab).docs===8 && control(ab).groups.USD.net===1675 && control(ab).groups.EUR.net===200,"AB control");
const ok=enrich(ab);
assert(ok.length===9 && ok.filter(r=>r.textState==="MISSING_TEXT").length===1,"left join");
assert(control(enrich(ab,"noLanguage")).rows===13 && control(enrich(ab,"noLanguage")).groups.USD.net===2775,"language");
assert(control(enrich(ab,"noCompany")).rows===12 && control(enrich(ab,"noCompany")).groups.USD.net===3175,"company");
const lostZero=a.filter(r=>r.line!=="L04");
assert(control(lostZero).groups.USD.net===1100 && compare(a,lostZero).missing===1,"zero row");
const compensating=a.map(r=>({...r,amount:r.line==="L02"?190:r.line==="L03"?-90:r.amount}));
assert(compare(a,compensating).deltaByCurrency.USD.signed===0 && compare(a,compensating).deltaByCurrency.USD.absolute===20,"compensating");
const wrongScope=[...a.filter(r=>!["L01","L03"].includes(r.line)),rows.find(r=>r.line==="L09")];
assert(control(wrongScope).groups.USD.net===1100 && compare(a,wrongScope).extra===1 && compare(a,wrongScope).missing===2,"wrong scope");
const missingTextDropped=ok.filter(r=>r.textState==="MATCH");
assert(control(missingTextDropped).rows===8 && control(missingTextDropped).groups.USD.net===1650,"missing text drop");
const duplicate=[...ab,ab[0]];
assert(compare(ab,duplicate).duplicate===1 && control(duplicate).rows===10,"duplicate");
const nullAmount=a.map(r=>({...r,amount:r.line==="L02"?null:r.amount}));
assert(control(nullAmount).groups.USD.known===3 && compare(a,nullAmount).notComparable===1,"null");
console.log("FIXTURE_AND_BOUNDARY_CHECKS_PASS");
console.log(JSON.stringify({U_A:control(a),U_AB:control(ab),U_NONE:control(expected("U_NONE"))},null,2));
```

Delta được giữ riêng theo currency; khóa thiếu/thừa/trùng hoặc tiền NULL chưa có delta dòng hợp lệ. Đầu ra kỳ vọng có nhãn PASS chỉ chứng minh các phép tính và giả định trong mã nhất quán trên fixture. Nó không chứng minh tenant đã gắn DAC, đã kiểm danh tính hoặc không có đường đọc rộng khác. Với tiền có phần lẻ, cần chọn biểu diễn và phép tính thập phân phù hợp; mã này dùng các số nguyên nhỏ để không đưa sai số dấu phẩy động vào bài tập.

## 9. Sản phẩm mẫu: hồ sơ thiết kế và nghiệm thu ranh giới

### 9.1. Quyết định đầu-cuối đã điền

```text
DESIGN_ID: SPACE-02 / V1
PURPOSE: Báo cáo quản trị chứng từ S1/2026/011/POSTED
SPACES: FIN_POLICY, FIN_DATA, ORG_REF, FIN_REPORT
RAW_TRUST_BOUNDARY: FIN_DATA chỉ cho nhóm kỹ thuật được tin cậy và được phê duyệt
POLICY_OWNER: Chủ chính sách tài chính; không giao cho người xem tự sửa
DATA_OWNER: Chủ dữ liệu tài chính
TEXT_OWNER: Chủ master data tổ chức
REPORT_OWNER: Chủ báo cáo tài chính
SHARED_INTERFACES: C-POL-01, C-FIN-01, C-ORG-01
REJECTED_INTERFACE: Raw chứng từ từ FIN_DATA sang FIN_REPORT
REPORT_MODELERS: Chỉ dùng protected view nhận chia sẻ và text tối thiểu
EXPECTED_U_A: L01-L05; 5 dòng; 4 chứng từ; 1100 USD / 80 EUR
EXPECTED_U_AB: L01-L08 + L14; 9 dòng; 8 chứng từ; 1675 USD / 200 EUR
EXPECTED_EXCEPTION: L14 thiếu text, giữ 25 USD và cờ MISSING_TEXT
DECISION: Phương án thiết kế có cơ sở trên fixture; chưa nghiệm thu cấu hình runtime
OPEN_GATE: Quyền hiệu lực, DAC, đối tượng và đường tiêu thụ phải kiểm trên sandbox được phép
```

Bốn quyết định thiết kế quan trọng:

1. **Tách người làm báo cáo khỏi FIN_DATA.** Họ không cần sửa hoặc xem nguồn thô. Chỉ nhận protected view; không dùng nhãn role hạn quyền trong cùng vùng thô để thay ranh giới tin cậy.
2. **Tách người sở hữu chính sách khỏi người viết báo cáo.** FIN_REPORT không duy trì bảng ánh xạ riêng. Nếu U_A cần B200, hồ sơ đi tới chủ chính sách, không chỉnh một filter trong báo cáo hoặc thêm bản sao quyền mới.
3. **Chia sẻ view tối thiểu với khóa và currency đủ dùng.** Bỏ ghi chú tự do không cần thiết nhưng giữ thành phần định danh và đơn vị tiền. Người nhận có thể kiểm số mà không nhận toàn bộ vùng raw.
4. **Master data được làm giàu theo hợp đồng riêng.** Thiếu text không làm mất fact; khóa công ty/ngôn ngữ được kiểm trước join. Chủ báo cáo nhìn thấy cả số đúng và ngoại lệ chưa đủ mô tả.

### 9.2. Bảng đầu ra của U_AB sau làm giàu

Các trường SOURCE/CLIENT/FYEAR/PERIOD/SNAPSHOT giữ SIM/100/2026/011/S1; bảng dưới rút gọn để đọc, không rút gọn khóa trong kiểm thử.

| LINE | COMPANY | DOC/ITEM | COST_CENTER | CENTER_TEXT | CURRENCY | AMOUNT | TEXT_STATE |
|---|---|---|---|---|---|---:|---|
| L01 | A100 | D101/10 | CC10 | Bán hàng | USD | 1000 | MATCH |
| L02 | A100 | D101/20 | CC20 | Hỗ trợ | USD | 200 | MATCH |
| L03 | A100 | D102/10 | CC10 | Bán hàng | USD | -100 | MATCH |
| L04 | A100 | D103/10 | CC30 | Chưa phân bổ | USD | 0 | MATCH |
| L05 | A100 | D104/10 | CC20 | Hỗ trợ | EUR | 80 | MATCH |
| L06 | B200 | D101/10 | CC10 | Bán hàng | USD | 600 | MATCH |
| L07 | B200 | D201/10 | CC40 | Hỗ trợ | USD | -50 | MATCH |
| L08 | B200 | D202/10 | CC40 | Hỗ trợ | EUR | 120 | MATCH |
| L14 | B200 | D204/10 | CC99 | `NULL` | USD | 25 | MISSING_TEXT |

Không cho rằng “view chạy được” là toàn bộ tiêu chí. Thiết kế phải có cửa kiểm nội dung và cửa kiểm truy cập. Một báo cáo đủ chín dòng dưới U_AB chưa chứng minh U_A bị giới hạn đúng; một báo cáo U_A đúng năm dòng cũng chưa chứng minh không có cột ngoài hợp đồng.

### 9.3. Ngoại lệ và tiêu chí chấp nhận

| Đầu vào đã chốt (Given) | Phép kiểm (When) | Đầu ra và quyết định bắt buộc (Then) |
|---|---|---|
| Fixture S1 và hai phạm vi đã duyệt | Đọc từng persona trên đúng đầu ra, so khóa/cột/amount | U_A đúng 5/4 và 1100 USD/80 EUR; U_AB đúng 9/8 và 1675 USD/200 EUR; không có L09–L13 |
| Text vi theo đủ khóa | So trước/sau join | U_AB giữ 9 khóa mỗi khóa một lần; L14 thiếu text nhưng 25 USD còn nguyên |
| Kết quả U_A có tổng USD đúng nhưng thay hai dòng bằng L09 | So khóa hai chiều trước kết luận số | Từ chối: thiếu L01/L03, thừa L09/C300 dù tổng 1100 USD vẫn đúng |
| M_REPORT cần làm báo cáo | Rà soát vai trò và đường vào sản phẩm | Không yêu cầu thành viên FIN_DATA; dùng đầu ra nhận chia sẻ trong FIN_REPORT và chính sách A100 |

Sản phẩm bàn giao của case là hồ sơ SPACE-02/V1 ở mục 9.1, ba hợp đồng ở mục 6, hai ma trận ở mục 7, bảng chín dòng ở mục 9.2 và bộ kiểm B01–B16. Các thành phần đi cùng nhau: bảng chín dòng là kết quả kỳ vọng tính từ fixture, không phải bằng chứng đã cấp quyền hay đã chạy Datasphere. Trên sandbox được phép, hồ sơ observed cần gắn với đúng persona, tên đối tượng/phiên bản, S1 và đường đọc; nếu chưa có các bằng chứng này thì cửa runtime vẫn chưa xác minh dù phép tính fixture đạt.

**Cửa chấp nhận riêng cho schema và quyền:** so các cột đi qua C-FIN-01 với danh sách cột đã chốt, không để bảng raw, ghi chú nội bộ hoặc chính sách người dùng đi sang FIN_REPORT. Người có thẩm quyền xác nhận tổng quyền hiệu lực và ranh giới thành viên theo ma trận; nhóm báo cáo không tự sửa role để hoàn tất ca thử. Nếu hai cửa này chưa đạt thì không công bố thiết kế đã nghiệm thu toàn bộ chỉ vì số tiền khớp.

**Ngoại lệ master data:** nếu hợp đồng báo cáo cho phép nhóm “chưa có mô tả”, có thể chấp nhận tính đúng fact với một ngoại lệ text còn mở. Nếu nghiệp vụ bắt buộc mọi dòng có phân loại tổ chức, điều kiện đầy đủ đó chưa đạt. Không tự gán CC99 vào “Hỗ trợ” để làm sạch bảng.

**Ngoại lệ truy cập:** nếu kết quả có dòng ngoài phạm vi đã duyệt, dừng đọc thêm và không phân phối. Giữ bằng chứng tối thiểu theo quy trình, chuyển đúng chủ dữ liệu/quản trị truy cập. Không tự thử các đường khác, mở rộng role hoặc dùng tài khoản rộng hơn để tiếp tục điều tra.

**Ngoại lệ bằng chứng:** nếu chỉ có ảnh chụp tổng và không xác nhận danh tính thực thi, trạng thái là chưa đủ bằng chứng. Không ghi “DAC hoạt động” từ một kết quả giống số kỳ vọng.

## 10. Bộ kiểm thử cho ranh giới và chất lượng

Mỗi ca là biến thể độc lập, bắt đầu lại từ dữ liệu gốc. Expected được chốt trước observed. Cột cuối là yêu cầu của bài, không phải biên bản đã chạy SAP.

| Mã | Ca kiểm | Kỳ vọng và ý nghĩa |
|---|---|---|
| B01 | U_A đọc đúng sản phẩm | 5 khóa/4 chứng từ, USD 1100/EUR 80 |
| B02 | U_AB đọc cùng lát | 9 khóa/8 chứng từ, USD 1675/EUR 200 |
| B03 | So vùng A100 chung | Cùng L01–L05 và cùng amount từng khóa |
| B04 | U_NONE không có ánh xạ trong mô phỏng | Không có dòng; phân biệt lỗi quyền đối tượng với tập rỗng |
| B05 | M_REPORT dùng đối tượng nhận chia sẻ | Phạm vi A100 theo bài; không cần raw hoặc thành viên space nguồn |
| B06 | U_A mất L04 bằng 0 | 4 dòng/3 chứng từ, tiền không đổi; không đạt độ phủ |
| B07 | L02=190, L03=-90 trong bản quan sát giả lập | Signed delta 0 nhưng abs delta 20 USD; hai giá trị sai |
| B08 | U_A bỏ L01/L03 rồi thêm L09 | 4 dòng; tổng USD vẫn 1100; thiếu hai khóa, thừa C300; không đạt |
| B09 | Bỏ điều kiện LANG khi làm giàu U_AB | 13 dòng, USD 2775/EUR 280; không đạt |
| B10 | Giữ vi nhưng bỏ COMPANY khỏi join | 12 dòng, USD 3175/EUR 200; không đạt |
| B11 | Loại L14 thiếu text | 8 dòng, USD 1650/EUR 200; không đạt giữ fact |
| B12 | Thêm bản sao L01 vào U_AB | 10 dòng/9 khóa, USD 2675; kiểm trùng phải chặn |
| B13 | Amount L02 thành NULL | U_A còn 3 amount USD đã biết; phần biết 900 USD, không phải tổng đầy đủ |
| B14 | Cột ghi chú ngoài hợp đồng xuất hiện | Từ chối bản giao dù các tổng đúng |
| B15 | Dự kiến thêm thành viên FIN_REPORT vào FIN_DATA | Đánh giá lại ranh giới, không duyệt chỉ để giải lỗi truy cập |
| B16 | Đổi key, nghĩa amount hoặc phạm vi C-FIN-01 | Đánh giá dependency và chạy lại các ca bị ảnh hưởng trước chấp nhận |

B14–B16 là ca rà soát thiết kế/metadata, không có phép tính tiền thay thế. B01–B13 kiểm dữ liệu tổng hợp cũng không thay kiểm role hiệu lực. Hai nhóm chứng cứ phải cùng có để chấp nhận một triển khai thật.

## 11. Vòng đời hợp đồng và thay đổi chủ sở hữu

### 11.1. Chia sẻ không chuyển giao toàn bộ trách nhiệm

FIN_DATA vẫn chịu trách nhiệm cho grain, số tiền, điều kiện lọc và kiểm soát tại đầu ra nguồn. FIN_REPORT chịu trách nhiệm cho phép ghép, công thức trình bày và phạm vi phân phối sản phẩm của mình. ORG_REF chịu trách nhiệm text; không được coi một nhãn sai là nguyên nhân đủ để sửa amount nguồn.

Nếu báo cáo cần thêm thuộc tính, yêu cầu đi qua hợp đồng C-ORG-01 hoặc C-FIN-01 tương ứng. Không tự sao chép bảng raw để né thời gian duyệt. Một đầu ra mới cần được xác nhận vừa cần thiết, vừa giữ ngữ nghĩa và phạm vi được phép.

### 11.2. Khi đổi cột hoặc loại bỏ đối tượng

Tài liệu [Outlining Objects in SAP Datasphere](https://learning.sap.com/courses/exploring-sap-datasphere-1/outlining-objects-in-sap-datasphere_e433cdfd-d2c9-4b74-86ce-526090925d74) giới thiệu release state và công cụ impact/lineage. Trong bài, quy tắc quản trị là: thay đổi phá hợp đồng cần một phương án kế nhiệm và xác nhận người nhận; không dùng khả năng kỹ thuật sửa được làm lý do bỏ qua kiểm soát thay đổi.

Trước khi ngừng chia sẻ C-FIN-01, người phụ trách cần xác định các đối tượng nhận dùng nó, báo cáo nào phụ thuộc và thời điểm chuyển đổi đã được duyệt. [Impact and Lineage Analysis](https://help.sap.com/docs/SAP_DATASPHERE/c8a54ee704e94e15926551293243fd1d/9da4892cb0e4427ab80ad8d89e6676b8.html) hỗ trợ xem quan hệ nguồn và phụ thuộc; nếu không có quyền nhìn một space thì sơ đồ không phải lý do mở rộng quyền. Dùng bằng chứng từ chủ sở hữu có thẩm quyền để hoàn thiện hồ sơ.

Không mặc định unshare là cách xóa mọi bản sao đã xuất hoặc dữ liệu đã lưu ở nơi khác. Hồ sơ vòng đời phải có danh mục bản giao và trách nhiệm xử lý chúng theo chính sách của đơn vị. Bài không yêu cầu thu hồi, xóa hay tác động hệ thống thật.

### 11.3. Người thay đổi, ranh giới không được trôi theo

Khi một kỹ sư đổi đội, tài liệu phải giúp người kế nhiệm biết họ vận hành hợp đồng nào, nhóm dữ liệu nào chưa được chia sẻ và ca nào cần chạy lại. Không gắn thiết kế vào tên một người duy nhất rồi để người đó tiếp tục giữ quyền rộng vì chưa kịp bàn giao.

Phiếu rà soát định kỳ của tình huống nên hỏi: chủ sở hữu còn đúng không; người được phép làm việc trong space còn đúng nhiệm vụ không; có đường dữ liệu mới hoặc bản sao mới không; ngoại lệ L14 đã được xử lý hay vẫn phải giữ cờ. Đó là kiểm tra trách nhiệm và sản phẩm, không phải lý do định kỳ mở thêm quyền cho cả đội.

## Lỗi thường gặp và cách sửa

| Cách làm sai | Vì sao gây vấn đề | Hướng sửa có thể kiểm chứng |
|---|---|---|
| Một space cho mọi người rồi chia thư mục | Tổ chức metadata không mô tả ranh giới tin cậy và quyền đọc raw | Đặt modeler báo cáo ở space nhận hợp đồng, rà soát quyền hiệu lực |
| Tách space theo từng tên cá nhân | Nhiều bản định nghĩa lệch nhau và khó bàn giao | Dựa vào trách nhiệm, hợp đồng và vòng đời; khác dòng dùng chính sách phù hợp |
| Gọi người quản trị là chủ dữ liệu | Người có khả năng thao tác chưa chắc có quyền quyết định ngữ nghĩa/phạm vi | Ghi riêng business owner, operator và consumer |
| Chia raw vì protected view chưa tiện dùng | Hợp đồng bảo vệ không còn là đường duy nhất tới dữ liệu cần dùng | Giải quyết đúng thiếu sót của hợp đồng, không thêm người vào vùng thô |
| Chỉ kiểm role theo tên | Cùng tên role ở space khác hoặc quyền khác có thể cho khả năng khác | Kiểm space áp dụng và tổng quyền hiệu lực theo tài liệu hiện hành |
| Dùng slicer A100 thay chính sách | Lựa chọn hiển thị không chứng minh dữ liệu ngoài phạm vi không đọc được | Kiểm đúng đường đọc bằng persona đã duyệt, không thay kiểm soát bằng UI |
| Dùng preview của kỹ sư nguồn để nghiệm thu U_A | Hai danh tính và ranh giới tin cậy khác nhau | Thu kết quả U_A trên đường tiêu thụ mục tiêu với bằng chứng danh tính |
| Bỏ COMPANY/LANG khỏi ghép text | Dòng được nhân hoặc gán sai mô tả | Kiểm khóa text, số lần khớp và tiền trước/sau join |
| Inner join để bỏ CC99 chưa có tên | Mất L14/25 USD, che ngoại lệ master data | Left join giữ fact và cờ MISSING_TEXT theo hợp đồng |
| Thấy tổng đúng rồi dừng kiểm | Mất dòng 0 hoặc sai lệch bù trừ vẫn giữ tổng | So khóa hai chiều, tần suất và amount từng khóa |
| Chia sẻ fact nhưng quên ngữ nghĩa phụ thuộc | Text/hierarchy/value help có thể không hoạt động đúng ở đích | Ghi và kiểm từng dependency được hỗ trợ, không chia raw hàng loạt |
| Cho rằng unshare xóa mọi tệp đã xuất | Bản giao cũ có vòng đời và audience riêng | Quản lý inventory bản giao và chính sách lưu/thu hồi độc lập |

## Bài thực hành

Các bài dùng đúng fixture mục 5; không cần tenant SAP. Mỗi biến thể độc lập, không cộng dồn dữ kiện lỗi.

### Bài 1. Phân chia trách nhiệm

Nhóm báo cáo đề nghị làm thành viên FIN_DATA để tự sửa một phép ghép tên. Hãy chỉ ra hai trách nhiệm đang bị trộn, chọn chỗ sửa đúng cho lỗi join tại FIN_REPORT và cho lỗi text tại ORG_REF. Viết một câu quyết định không cấp thêm quyền.

<details>
<summary>Gợi ý đối chiếu Bài 1</summary>

Nhóm báo cáo chịu trách nhiệm cách ghép text nhận chia sẻ; chủ master data chịu trách nhiệm tính đúng/duy nhất của text nguồn. Nếu thiếu COMPANY hoặc LANG ở phép ghép FIN_REPORT thì sửa logic báo cáo trong môi trường được phép; nếu ORG_REF có hai text cùng khóa hiệu lực thì ghi ngoại lệ và chuyển chủ text. Không trường hợp nào tự yêu cầu quyền raw tài chính. Quyết định mẫu: “Giữ ranh giới FIN_DATA; xử lý lỗi tại hợp đồng/đối tượng có bằng chứng sai, chỉ thử lại sau thay đổi được duyệt.”

</details>

### Bài 2. Tính đúng phần khác biệt hai người dùng

Tính số dòng, số chứng từ và tổng theo tiền tệ riêng cho B200. Giải thích vì sao DOC D101 ở A100 và B200 không làm số chứng từ U_AB bị gộp, và vì sao không tạo một tổng chênh duy nhất bằng 695.

<details>
<summary>Gợi ý đối chiếu Bài 2</summary>

B200 có L06/L07/L08/L14: 4 dòng, 4 chứng từ; USD 575, EUR 120. U_A có 4 chứng từ, U_AB có 8; khóa chứng từ gồm COMPANY nên D101/A100 khác D101/B200. Số 695 là phép cộng hai đơn vị tiền chưa quy đổi, không có nghĩa tiền tệ hợp lệ trong hợp đồng này. Vùng A100 chung vẫn phải đối chiếu từng khóa.

</details>

### Bài 3. Tổng USD đúng nhưng phạm vi sai

Bản quan sát U_A mất L01 và L03, lại chứa L09. Hãy tính số dòng, USD/EUR, khóa thiếu/thừa và quyết định. Có được kết luận chắc chắn nguyên nhân là DAC chưa gắn không?

<details>
<summary>Gợi ý đối chiếu Bài 3</summary>

Còn L02/L04/L05/L09, tức 4 dòng. USD = 200 + 0 + 900 = 1100; EUR = 80. Thiếu hai khóa của L01/L03, thừa khóa C300 của L09. Từ chối do sai độ phủ và vượt phạm vi dù tiền giống chuẩn. Chưa biết nguyên nhân triển khai: có thể sai đối tượng, danh tính, snapshot, cấu hình hoặc đường đọc. Giữ bằng chứng tối thiểu và chuyển đầu mối có thẩm quyền; không tiếp tục đọc ngoài kế hoạch để tự tìm đường truy cập khác.

</details>

### Bài 4. Text nhận chia sẻ làm phình dữ liệu

Với U_AB, so hai lỗi: bỏ LANG nhưng giữ COMPANY; giữ vi nhưng bỏ COMPANY. Tính số dòng và USD/EUR của từng lỗi. Có nên dùng SUM(DISTINCT AMOUNT) để sửa không?

<details>
<summary>Gợi ý đối chiếu Bài 4</summary>

Bỏ LANG làm bốn dòng A100 dùng CC10/CC20 có thêm bản sao: 13 dòng, USD 2775, EUR 280. Bỏ COMPANY làm ba dòng dùng CC10 khớp hai công ty: 12 dòng, USD 3175, EUR 200. Không dùng SUM(DISTINCT AMOUNT): nó khử giá trị tiền bằng nhau chứ không sửa quan hệ khóa; một dữ liệu khác có hai chứng từ hợp lệ cùng tiền sẽ bị mất. Sửa đúng điều kiện và kiểm từng khóa sau join.

</details>

### Bài 5. Đủ số nhưng thiếu tên

Đầu ra U_AB giữ L14 và đúng tất cả tiền, nhưng chủ báo cáo yêu cầu “mọi dòng đều có tên trung tâm chi phí”. Viết hai kết luận tách biệt: tính đúng fact và tính đầy đủ text. Nêu việc cần làm, việc không được làm.

<details>
<summary>Gợi ý đối chiếu Bài 5</summary>

Fact đạt kỳ vọng 9 khóa/8 chứng từ, 1675 USD/200 EUR trên fixture. Điều kiện mọi dòng có text chưa đạt vì B200/CC99 thiếu, liên quan L14/25 USD. Giữ cờ và chuyển ORG_REF xác nhận mã/text. Không xóa L14, đổi CC99 thành mã khác, tự bịa tên hoặc sửa amount để làm báo cáo trông đầy đủ. Chỉ công bố trạng thái được chủ báo cáo chấp thuận theo đúng điều kiện còn thiếu.

</details>

### Bài 6. Đổi chủ sở hữu và hợp đồng

Chủ tài chính muốn đổi tên cột AMOUNT thành NET_AMOUNT, đổi nghĩa từ tiền có dấu sang trị tuyệt đối, đồng thời ngừng chia sẻ V_FIN_ITEM_SEC ngay. Nêu vì sao đây không phải một thay đổi trình bày, ba bằng chứng cần có trước khi chấp nhận và cách giữ giới hạn quyền trong đánh giá tác động.

<details>
<summary>Gợi ý đối chiếu Bài 6</summary>

Tên cột là một phần giao diện; đổi nghĩa tiền làm số của U_AB/USD từ net 1675 sang tổng trị tuyệt đối 1975 nếu vẫn cộng theo cùng nhóm. Thay đổi phá hợp đồng chứ không chỉ format. Cần xác nhận nghiệp vụ/phương án kế nhiệm, dependency của đối tượng nhận/báo cáo và bộ kiểm chứng cả khóa/measure/phạm vi trên phiên bản mới. Chỉ ngừng giao diện cũ theo chuyển đổi đã phê duyệt. Nếu sơ đồ dependency không nhìn thấy một space do thiếu quyền, lấy xác nhận từ chủ sở hữu được phép, không tự mở rộng quyền của người rà soát.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao khác công ty được xem chưa tự động đòi hỏi một space mới cho mỗi người?
2. Vì sao modeler trong FIN_REPORT khác modeler trong FIN_DATA về rủi ro của bài?
3. Một scoped role cần được mô tả thêm những gì ngoài tên role?
4. Vì sao bảng chính sách nhận chia sẻ cần được xử lý theo hướng dẫn permissions entity, không chỉ join vào báo cáo?
5. Một view có tổng đúng có thể đồng thời sai phạm vi và thiếu chứng từ không? Chỉ ra ca cụ thể.
6. Khác biệt giữa lỗi truy cập, tập rỗng và dòng tiền bằng không là gì?
7. Ngừng chia sẻ một đối tượng có đủ để kết luận mọi bản dữ liệu đã rời nguồn đều hết hiệu lực truy cập không?

<details>
<summary>Gợi ý trả lời tự kiểm tra</summary>

1. Nếu cùng trách nhiệm, định nghĩa và vòng đời, khác tập dòng có thể được quản lý bằng chính sách ở đầu ra phù hợp; việc tách space cần lý do ranh giới tin cậy/trách nhiệm, không chỉ danh sách người.
2. FIN_REPORT chỉ nhận đầu ra đã kiểm soát; FIN_DATA chứa dữ liệu rộng và công cụ cho nhóm kỹ thuật được tin cậy. Không dùng kết quả của người trong vùng thô để chứng minh giới hạn dành cho người tiêu thụ.
3. Space áp dụng, người dùng/nhóm, nhiệm vụ và tổng quyền hiệu lực từ các vai trò khác; sau đó tách riêng phạm vi dữ liệu ở đúng đường đọc.
4. Đây là cấu phần kiểm soát có chủ sở hữu và quy tắc kỹ thuật. Tài liệu yêu cầu view bọc ở space nhận cho permissions entity; một join báo cáo không thay thế cơ chế bảo vệ và có thể làm nhân dòng nếu ánh xạ không duy nhất.
5. Có: B08 mất L01/L03 rồi thêm L09 vẫn ra USD 1100/EUR 80, nhưng thiếu hai khóa và thừa công ty C300.
6. Lỗi truy cập chưa đọc được dữ liệu; tập rỗng là không có dòng trong điều kiện đã xác minh; L04 là một item hợp lệ có AMOUNT 0. Mất L04 không đổi tiền nhưng làm thiếu chứng từ.
7. Không. Cần biết các bản xuất, bản lưu và đường tiêu thụ khác cùng chính sách của chúng; unshare chỉ là một hành động trên quan hệ chia sẻ cụ thể, không phải bằng chứng xóa mọi bản sao.

</details>

## Checklist nghiệm thu bản thiết kế

- [ ] Mỗi nhóm đối tượng có business owner, operator, consumer và đầu mối duyệt thay đổi.
- [ ] Mỗi space có lý do ranh giới; không đồng nhất space với tenant/máy chủ hoặc cam kết hiệu năng.
- [ ] Đã xác nhận loại storage phù hợp; thiết kế view/DAC này không bị áp nguyên sang file spaces.
- [ ] Nhóm báo cáo không được đưa vào FIN_DATA chỉ để dùng dữ liệu; quyền hiệu lực được rà soát riêng.
- [ ] C-POL-01, C-FIN-01 và C-ORG-01 ghi đủ đối tượng, schema, grain, phạm vi và vòng đời.
- [ ] Chính sách và đầu ra bảo vệ theo đúng cơ chế hỗ trợ; không dùng slicer hoặc join báo cáo thay quyền dòng.
- [ ] Expected được chốt độc lập: U_A 5/4, U_AB 9/8; tiền theo currency khớp mục 5.
- [ ] Kiểm cả thiếu, thừa, trùng, khác amount và cột ngoài hợp đồng; không chỉ so grand total.
- [ ] Text vi theo đủ khóa; L14/25 USD còn nguyên với MISSING_TEXT, không bị inner join xóa.
- [ ] Dependency text/hierarchy/value help được ghi riêng theo loại đối tượng và phiên bản thực dùng.
- [ ] Ca không ánh xạ, dòng 0, bù trừ, C300, NULL và join nhân dòng đều có kỳ vọng rõ.
- [ ] Runtime chưa chạy không được ghi đạt; bằng chứng danh tính và đường đọc là cửa riêng.
- [ ] Có phương án thay đổi/ngừng chia sẻ và trách nhiệm đối với bản sao, không giả định unshare xóa mọi bản giao.
- [ ] Không cấp quyền, truy cập dữ liệu thật, triển khai, publish hoặc gửi dữ liệu trong bài thiết kế này.

## 12. Tổng kết

Space có giá trị khi nó làm rõ nơi người có trách nhiệm được làm việc và nơi dữ liệu đi qua một hợp đồng được kiểm chứng. Trong phương án này, FIN_POLICY giữ quyền quyết định phạm vi, FIN_DATA giữ trách nhiệm số tiền và đầu ra bảo vệ, ORG_REF giữ chất lượng tên, còn FIN_REPORT tạo sản phẩm từ những đầu ra được phép.

Kết quả cần nhớ không phải bốn tên space. Đó là khả năng chứng minh U_A chỉ có L01–L05, U_AB có thêm đúng bốn dòng B200, phép làm giàu không nhân hoặc loại fact, và mọi điều chưa được kiểm trên runtime vẫn được ghi đúng giới hạn. Không mở rộng quyền hay sửa số nguồn để làm một báo cáo trông khớp.

## Tài liệu tham khảo

Các nguồn SAP chính thức sau giải thích cơ chế sản phẩm. Thiết kế bốn space, hợp đồng, chính sách, fixture, phép tính và ca nghiệm thu của bài là nội dung học tập tự xây dựng. Nội dung sản phẩm cần được đối chiếu lại theo phiên bản và loại space thực tế; trang Help không đọc được trực tiếp có thể đối chiếu qua nội dung được lập chỉ mục chính thức.

1. [SAP Learning — Outlining Spaces](https://learning.sap.com/courses/exploring-sap-datasphere-1/outlining-spaces_d111e8ef-ddc6-4dd4-91ac-4bcbced48ba2): space, storage type, tài nguyên và scoped-role context.
2. [SAP Help — Securing Data with Data Access Controls](https://help.sap.com/docs/SAP_DATASPHERE/d0ecd6f297ac40249072a44df0549c1a/a032e51c730147c7a1fcac125b4cfe14.html): DAC, permissions entity và giới hạn áp dụng.
3. [SAP Learning — Working with Data Access Controls](https://learning.sap.com/courses/exploring-sap-datasphere-1/working-with-data-access-controls_d25acd35-1aa9-483d-b287-6b8918cbe9d3): bảo vệ mức dòng và ngữ cảnh chia sẻ/tiêu thụ của đối tượng được bảo vệ.
4. [SAP Help — Sharing Entities and Task Chains to Other Spaces](https://help.sap.com/docs/SAP_DATASPHERE/be5967d099974c69b77f4549425ca4c0/64b318f8afd74bb78467cf56eb44294f.html?locale=en-US&state=PRODUCTION&version=cloud): loại đối tượng và associated entity cần xét khi chia sẻ.
5. [SAP Help — Create a Scoped Role to Assign Privileges to Users in Spaces](https://help.sap.com/docs/SAP_DATASPHERE/9f804b8efa8043539289f42f372c4862/b5c4e0b6c462414783ebbfc053815521.html?locale=en-US): phạm vi người dùng–role–space và kế thừa scoped privileges.
6. [SAP Help — Privileges and Permissions](https://help.sap.com/docs/SAP_DATASPHERE/9f804b8efa8043539289f42f372c4862/d7350c6823a14733a7a5727bad8371aa.html): phân biệt quyền đối tượng, đọc dữ liệu và quyền toàn cục.
7. [SAP Learning — Outlining Objects in SAP Datasphere](https://learning.sap.com/courses/exploring-sap-datasphere-1/outlining-objects-in-sap-datasphere_e433cdfd-d2c9-4b74-86ce-526090925d74): loại đối tượng, vòng đời và quan hệ phụ thuộc.
8. [SAP Help — Impact and Lineage Analysis](https://help.sap.com/docs/SAP_DATASPHERE/c8a54ee704e94e15926551293243fd1d/9da4892cb0e4427ab80ad8d89e6676b8.html): xem quan hệ nguồn/đích và giới hạn hiển thị khi không có quyền space.
