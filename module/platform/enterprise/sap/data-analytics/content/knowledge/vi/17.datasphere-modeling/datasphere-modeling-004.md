# Thiết kế phân cấp công ty và tổ chức phục vụ báo cáo

> **Trọng tâm bài học:** Phân cấp phải giải thích được mỗi công ty đi theo đường nào, thuộc phiên bản nào và góp bao nhiêu vào từng nút theo từng currency. **Nguyên tắc cốt lõi:** Chỉ nghiệm thu khi khóa, membership, ngày tham chiếu, tập fact và audience cùng khớp; tổng gốc đúng không thay thế các cổng còn lại.

## Mục tiêu học tập

- Phân biệt mục đích cây tổ chức, dạng parent-child/level-based và điều kiện dùng external hierarchy hoặc directory.
- Thiết kế khóa company/node/hierarchy và kiểm tính duy nhất của leaf cùng đường tới gốc.
- Chọn đúng phiên bản theo ngày tham chiếu, tách ORIGINAL_JUNE khỏi PRO_FORMA_NOV trên cùng snapshot fact.
- Tính closure, contribution, tổng node/currency và bridge membership mà không cộng trùng các cấp.
- Phát hiện orphan, cycle, occurrence lặp, mất dòng 0 và sai mapping dù các tổng tiền vẫn khớp.
- Viết biên bản tách PASS fixture, HOLD phát hành và bằng chứng runtime/audience chưa được kiểm.

Một tổng doanh thu toàn bộ tập dữ liệu có thể giữ nguyên trong khi doanh thu của hai khối tổ chức đều sai. Nguyên nhân không nhất thiết nằm ở chứng từ: một công ty được gắn vào hai nhánh, phiên bản tổ chức cũ bị trộn với phiên bản mới, hoặc cùng một nhãn hiển thị bị dùng thay cho hai mã công ty khác nhau đều có thể gây sai lệch.

Bài này thuộc chương **Mô hình Datasphere** của module **SAP_DATA_ANALYTICS**. Mục tiêu là thiết kế đường đi từ dòng chứng từ đến công ty, từ công ty đến các nút tổ chức, rồi chứng minh rằng việc drill-down và roll-up giữ đúng tập giao dịch và số tiền. Trọng tâm không phải vẽ một cây đẹp mà là xác định: cây nào, cho mục đích gì, ở ngày tham chiếu nào, với dữ liệu và người xem nào.

**Ranh giới thực hành:** Tất cả công ty, chứng từ, phân cấp, số tiền và mã bằng chứng trong bài là tổng hợp. JavaScript chỉ tính trên mảng trong bộ nhớ; không kết nối SAP, không tạo hay triển khai object, không chạy truy vấn trên tenant, không sửa quyền và không xuất dữ liệu thật. Các bước thiết kế Datasphere dưới đây là bản đặc tả để kiểm chứng, không phải biên bản đã thao tác thành công trên SAP.

## 1. Bắt đầu bằng câu hỏi báo cáo, không bằng tên cột Parent

### 1.1 Một mã công ty không có duy nhất một cách nhóm

Một tổ chức có thể cần đồng thời các cách nhìn:

- Theo tổ chức quản trị: công ty → khối → toàn bộ phạm vi quản trị.
- Theo địa lý: công ty → thị trường → khu vực.
- Theo trách nhiệm kinh doanh: công ty → đơn vị phụ trách → nhóm điều hành.
- Theo phạm vi pháp lý phục vụ một báo cáo riêng đã được phê duyệt.

Các cách nhìn có thể dùng chung công ty lá nhưng không cùng quan hệ cha–con. Không được lấy cây quản trị làm bằng chứng về quyền sở hữu pháp lý. Cũng không được gọi tổng số học các chứng từ là báo cáo hợp nhất kế toán: bài không có tỷ lệ sở hữu, loại trừ nội bộ, chuyển đổi tiền tệ, điều chỉnh hợp nhất hay các bước kế toán bắt buộc khác.

Trong tình huống của bài, **ORG_REPORTING** là cây nhóm công ty phục vụ phân tích nội bộ. Nút gốc có nghĩa “toàn bộ công ty trong hợp đồng báo cáo này”, không có nghĩa “tập đoàn đã hợp nhất”. Tên nghiệp vụ trên màn hình và phiếu bàn giao phải giữ sự phân biệt đó.

### 1.2 Hợp đồng trước khi mô hình hóa

| Câu hỏi phải chốt | Quy ước của tình huống học tập |
|---|---|
| Chỉ tiêu | Giá trị chứng từ có dấu, cộng được theo dòng trong cùng currency và cùng đơn vị minor |
| Grain fact | Một dòng chứng từ theo system/client/ledger/company/năm/document/item |
| Phạm vi fact | S4A, client 100, ledger 0L, kỳ 2026-06, snapshot bất biến `FACT_JUN_C1` |
| Lá tổ chức | Công ty, nhận dạng bằng system/client/company; không dùng tên công ty |
| Mục đích phân cấp | ORG_REPORTING, nhóm tổ chức phục vụ báo cáo quản trị nội bộ |
| Quan hệ được chấp nhận | Mỗi công ty xuất hiện đúng một lần và có đúng một đường tới gốc trong từng phiên bản |
| Nút nhận chứng từ | Chỉ công ty lá; nút nhóm không nhận thêm fact trong hợp đồng này |
| Chọn cấu trúc | Một phiên bản đã được duyệt tại đúng ngày tham chiếu |
| Chính sách thiếu cấu trúc | HOLD hoặc UNKNOWN, giữ khóa fact; không tự gắn về gốc để làm tổng khớp |
| Tiền tệ | VND-minor và USD-minor được cộng riêng; không có tổng quy đổi chung |
| Kết luận | PASS/HOLD theo từng cổng và phạm vi bằng chứng; runtime SAP chưa thực hiện |

Một fact có thể dùng nhiều dimension khác. Nhưng việc thêm Customer, Product hoặc Cost Center không được âm thầm thay đổi grain fact hay cây công ty đang xét. Nếu nhu cầu thực là phân cấp phòng ban hoặc cost center, phải lập hợp đồng lá và miền khóa tương ứng; không gán một company code như thể nó tự nhận dạng được mọi đơn vị tổ chức.

## 2. Chọn cách biểu diễn phù hợp trong Datasphere

### 2.1 Parent-child và level-based là hai dạng khác nhau

Tài liệu SAP phân biệt parent-child có quan hệ đệ quy và độ sâu có thể khác nhau, với level-based dùng các cột cấp cố định. Khi khai báo parent-child, cột child phải là khóa, và parent và child phải cùng kiểu dữ liệu; dimension nhiều cột khóa cần mapping đủ. Level-based không được hỗ trợ cho dimension có hơn một cột khóa trong hướng dẫn được đối chiếu. Đây là điều kiện công cụ, không phải lý do bỏ bớt khóa nghiệp vụ. [SAP: Add a Hierarchy to a Dimension](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Modeling-Data-in-the-Data-Builder/add-a-hierarchy-to-a-dimension-218b7e6.md)

Với dữ liệu của bài, hai cách trình bày đều có thể mô tả cùng đường đi:

| Lá công ty | Cột cấp 1 | Cột cấp 2 | Cột cấp 3 |
|---|---|---|---|
| S4A/100/VN10 | ALL | NORTH | VN10 |
| S4A/100/VN20 | ALL | NORTH | VN20 |
| S4A/100/TH10 | ALL | SOUTH | TH10 |
| S4A/100/0010 | ALL | SOUTH | 0010 |

Bảng trên chỉ là biểu diễn phẳng **R1** của lab. Không dùng nó để kết luận level-based phù hợp với mọi dimension công ty. Đặc biệt, khóa công ty của lab là ba thành phần, nên không ánh xạ trực tiếp bảng này thành một dimension level-based nhiều khóa trái điều kiện đã nêu. Muốn dùng khóa đại diện duy nhất, phải có mapping một-một được kiểm soát và vẫn giữ đủ khóa nguồn để đối chiếu; không ghép chuỗi tùy tiện rồi gọi là đã giải quyết.

Parent-child phù hợp hơn với tình huống hiện tại vì cần giữ node ID và quan hệ từng phiên bản rõ ràng. Quyết định đó không có nghĩa parent-child tự sửa dữ liệu lỗi. SAP liệt kê multiple parents, unassigned members và cycle handling là các khả năng không được hỗ trợ trong chủ đề trên. Do đó bài đặt cổng chặn chúng **trước** khi công bố, thay vì dựa vào một hành vi tự chữa chưa được chứng minh.

### 2.2 Nội bộ, external hierarchy và hierarchy with directory

Một external hierarchy lưu quan hệ cha–con trong entity riêng và được liên kết với dimension. Tài liệu SAP yêu cầu nhận dạng child bằng khóa và chọn các cột parent/child phù hợp. [SAP: Create an External Hierarchy for Drill-Down](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Modeling-Data-in-the-Data-Builder/create-an-external-hierarchy-for-drill-down-dbac7a8.md)

Nếu cần danh mục nhiều cây, nhiều phiên bản hoặc nhiều loại nút, cân nhắc **Hierarchy with Directory**. Tài liệu SAP mô tả directory nhận dạng các hierarchy, entity quan hệ có khóa hierarchy và child, các association tới dimension của từng loại nút; chỉ một loại được xác định là data node. Các cột định danh của loại nút khác phải để trống ở dòng không thuộc loại đó. Đây là lý do không điền company code vào mọi dòng nhóm. [SAP: Create a Hierarchy with Directory](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Modeling-Data-in-the-Data-Builder/create-a-hierarchy-with-directory-36c39ee.md)

Trong bài, `ORG_R1` và `ORG_R2` là **mã cấu trúc do lab đặt**, không phải tên version mặc định do Datasphere tự sinh. Có hai phương án thiết kế trên giấy:

1. Lọc và kiểm đúng một cấu trúc trước, tạo external parent-child hierarchy chỉ chứa cấu trúc đó.
2. Duy trì directory với ID phân biệt, mapping và ngày hiệu lực phù hợp; consumer phải chọn đúng cấu trúc.

Không thực hiện cả hai rồi UNION kết quả để tạo “tổng đầy đủ”. Hai phiên bản là hai cách phân loại cùng dữ liệu, không phải hai phần không giao nhau của dữ liệu.

### 2.3 Tách mô hình logic lab khỏi metadata SAP

Oracle ở mục 6 dùng một bảng node thống nhất để kiểm đồ thị. Đó không phải file import, CSN hoặc schema đầy đủ của SAP. Khi thiết kế Hierarchy with Directory thật, cần tách rõ dimension dữ liệu công ty, dimension nút nhóm, directory và entity hierarchy theo metadata công cụ.

| Thành phần dự kiến | Ý nghĩa | Khóa/mapping cần chứng minh |
|---|---|---|
| `D_COMPANY_LAB` | Data node dimension, một công ty trong miền nguồn | system/client/company; fact association phải đủ ba thành phần |
| `D_ORG_GROUP_LAB` | Tên và thuộc tính nút nhóm | group ID có namespace; không giả làm company |
| `D_ORG_DIRECTORY_LAB` | Danh mục cấu trúc được duyệt | hierarchy ID; mục đích, ngày hiệu lực và nhãn không thay ID |
| `H_ORG_LAB` | Quan hệ cha–con theo cấu trúc | hierarchy ID + node ID; parent trong cùng hierarchy |
| Node type COMPANY | Gắn node của cây với khóa công ty | Chỉ các trường định danh công ty có giá trị |
| Node type GROUP | Gắn node nhóm với dimension nhóm | Chỉ trường định danh nhóm có giá trị |
| Text entities nếu cần | Tên theo ngôn ngữ | Giữ association và khóa/ngôn ngữ rõ; text không làm đổi membership |

Chỉ đổi semantic usage thành Dimension hoặc Hierarchy không tạo ra dữ liệu sạch. Dimension là nơi tổ chức thuộc tính phân loại số đo, nhưng tính duy nhất, miền khóa và association vẫn phải được kiểm bằng dữ liệu cụ thể. [SAP: Create a Dimension to Categorize Data](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Modeling-Data-in-the-Data-Builder/create-a-dimension-to-categorize-data-5aae0e9.md)

## 3. Phiên bản, ngày tham chiếu và góc nhìn lịch sử

### 3.1 Hai thời gian không được trộn

Trong lab có hai câu hỏi hợp lệ nhưng khác nghĩa:

- **ORIGINAL_JUNE:** phân tích fact tháng 6 theo tổ chức tại 30/06/2026, chọn ORG_R1.
- **PRO_FORMA_NOV:** giữ nguyên fact tháng 6, phân loại lại theo tổ chức tại 30/11/2026, chọn ORG_R2 để so sánh quản trị giả định.

Câu hỏi thứ hai không thay ngày ghi sổ của chứng từ, không phải doanh thu tháng 11, và không tự thay kết quả báo cáo tháng 6 đã phát hành. Nó cần nhãn pro forma và sự chấp nhận của chủ báo cáo. Nhờ cố định fact, bài cho thấy thay cấu trúc làm dịch chuyển số giữa hai khối mà tổng gốc theo currency không đổi.

| Hierarchy ID | Family lab | Hiệu lực từ | Hiệu lực đến | Trạng thái lab |
|---|---|---|---|---|
| ORG_R1 | ORG_REPORTING | 2026-01-01 | 2026-06-30 | APPROVED |
| ORG_R2 | ORG_REPORTING | 2026-07-01 | 2026-12-31 | APPROVED |

Hai đầu ngày trong bảng lab đều được tính **bao gồm**. Tài liệu SAP về time dependency cũng mặc định inclusive hai đầu, có cơ chế đổi boundary bằng annotation, và cảnh báo khoảng hiệu lực chồng có thể sinh dòng trùng. Ngày tham chiếu của analytic model có thể được điều khiển bằng reference date variable thay vì mặc định ngày hiện tại. Không được suy từ đó rằng mọi association tự đánh giá riêng theo posting date của từng fact. [SAP: Enable Time-Dependency for a Dimension or Text Entity](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Modeling-Data-in-the-Data-Builder/enable-time-dependency-for-a-dimension-or-text-entity-11b2ff4.md)

Oracle chỉ chọn ID đã khai báo từ bảng ngày này. Nó không triển khai toàn bộ time-dependent hierarchy runtime của SAP. Nếu dữ liệu nguồn dùng khoảng nửa mở, thời gian UTC hoặc các mốc khác, cần chuyển đổi có hợp đồng và kiểm ngày biên; không copy điều kiện ngày của lab sang nguồn thật.

### 3.2 Ngày biên là ca kiểm bắt buộc

| Ngày tham chiếu | Phiên bản lab phải chọn | Lý do |
|---|---|---|
| 2026-06-30 | ORG_R1 | Ngày cuối R1 được tính bao gồm |
| 2026-07-01 | ORG_R2 | Ngày đầu R2 được tính bao gồm |
| 2026-11-30 | ORG_R2 | Thuộc khoảng R2 |
| 2027-01-01 | Không có | HOLD/UNKNOWN cho cây yêu cầu, không tự kéo dài R2 |

Nếu ai sửa R1 thành hết hiệu lực 01/07 nhưng vẫn giữ R2 bắt đầu 01/07, ngày đó có hai ứng viên. Không chọn dòng cuối theo thứ tự đọc. Nếu R2 bắt đầu 02/07 thì 01/07 là khoảng hở. Cả hai lỗi đều khác với “fact không có doanh thu trong ngày”.

### 3.3 Một bản thay đổi phải giải thích được

R2 chuyển VN20 từ NORTH sang SOUTH và chuyển 0010 từ SOUTH sang NORTH. Đây là hai thay đổi giả định đã được chủ báo cáo chấp nhận trong lab; không có công ty mới hoặc bị loại khỏi phạm vi.

Giữ danh sách chênh lệch membership bên cạnh biểu đồ. Nếu tổng gốc không đổi nhưng người xem thấy NORTH giảm, người làm mô hình phải chỉ ra được những lá nào đã đổi nhánh và bao nhiêu giá trị theo mỗi currency đã di chuyển. Không được gọi chênh lệch tổ chức này là tăng/giảm doanh thu kinh doanh khi fact không đổi.

## 4. Fixture để tự kiểm trước khi xem oracle

### 4.1 Công ty và danh tính lá

| companyKey lab | Company code | Tên hiển thị | Node ID trong cây |
|---|---|---|---|
| S4A/100/VN10 | VN10 | Công ty Miền Bắc | C_S4A_100_VN10 |
| S4A/100/VN20 | VN20 | Công ty Dịch vụ | C_S4A_100_VN20 |
| S4A/100/TH10 | TH10 | Công ty Thị trường | C_S4A_100_TH10 |
| S4A/100/0010 | 0010 | Công ty Dịch vụ | C_S4A_100_0010 |

Hai công ty có cùng tên nhưng khác khóa. Mã `0010` là chuỗi, không chuyển thành số 10. Dấu `/` và `_` trong định danh lab nằm trong miền ký tự cố định của ví dụ; production cần encoding hoặc khóa chuẩn tránh va chạm, không chỉ nối các trường tùy ý.

### 4.2 Fact `FACT_JUN_C1`

Mọi dòng có system=S4A, client=100, ledger=0L, fiscalYear=2026, item=001 và period=2026-06. Cột `id` chỉ là nhãn dễ đọc; document là định danh nghiệp vụ độc lập, giữ dạng chuỗi. `signedMinor` đã có dấu đúng theo hợp đồng nguồn; không đổi dấu lần nữa từ tên loại chứng từ.

| id | Document | Company | Currency | signedMinor | Ý nghĩa trong phép kiểm |
|---|---|---|---|---:|---|
| F01 | 000001 | VN10 | VND | 1200000 | Dòng dương |
| F02 | 000002 | VN10 | VND | -200000 | Dòng âm vẫn thuộc công ty |
| F03 | 000003 | VN20 | VND | 500000 | Giá trị đổi nhánh ở R2 |
| F04 | 000004 | VN20 | VND | 0 | Mất dòng này không đổi tổng tiền |
| F05 | 000005 | TH10 | USD | 12500 | USD minor, không phải 12500 USD nguyên |
| F06 | 000006 | TH10 | USD | -500 | Khoản âm, phải giữ dấu |
| F07 | 000007 | 0010 | VND | 300000 | Company code có số 0 đầu |
| F08 | 000008 | 0010 | USD | 2000 | Một công ty có hai currency trong fixture |
| F09 | 000009 | 0010 | VND | -50000 | Điều chỉnh có dấu |

Các giá trị minor là dữ liệu tổng hợp đã chuẩn hóa đơn vị. Bài không thực hiện currency conversion hoặc tự đoán số chữ số thập phân của một trường SAP cụ thể.

### 4.3 Cấu trúc cha–con

`G_ALL` là gốc. NORTH/SOUTH là nhãn quản trị, không suy ra mã quốc gia từ tên công ty. Root có parent=NULL; mọi node khác phải chỉ tới một parent hiện hữu trong cùng cấu trúc. Quy ước root này thuộc lab, không phải tuyên bố mọi nguồn SAP đều mã hóa root như vậy.

| Node ID | Type | Parent trong R1 | Parent trong R2 | Khóa data node |
|---|---|---|---|---|
| G_ALL | GROUP | NULL | NULL | Không có |
| G_NORTH | GROUP | G_ALL | G_ALL | Không có |
| G_SOUTH | GROUP | G_ALL | G_ALL | Không có |
| C_S4A_100_VN10 | COMPANY | G_NORTH | G_NORTH | S4A/100/VN10 |
| C_S4A_100_VN20 | COMPANY | G_NORTH | G_SOUTH | S4A/100/VN20 |
| C_S4A_100_TH10 | COMPANY | G_SOUTH | G_SOUTH | S4A/100/TH10 |
| C_S4A_100_0010 | COMPANY | G_SOUTH | G_NORTH | S4A/100/0010 |

Mỗi phiên bản có bảy node, một gốc, sáu cạnh, bốn data node. Việc hai phiên bản dùng lại Node ID không sai nếu danh tính đầy đủ của quan hệ có Hierarchy ID. Chỉ lấy Node ID rồi trộn R1/R2 sẽ vi phạm uniqueness hoặc tạo nhiều parent cho cùng công ty.

### 4.4 Tính tay các tổng độc lập

Từ bảng fact:

- VN10/VND = 1200000 − 200000 = **1000000**.
- VN20/VND = 500000 + 0 = **500000**; có **hai** khóa fact, không phải một.
- TH10/USD = 12500 − 500 = **12000 minor**.
- 0010/VND = 300000 − 50000 = **250000**; 0010/USD = **2000 minor**.
- G_ALL/VND = 1000000 + 500000 + 250000 = **1750000**.
- G_ALL/USD = 12000 + 2000 = **14000 minor**.

| Node nhóm | R1 VND | R1 USD minor | R2 VND | R2 USD minor |
|---|---:|---:|---:|---:|
| G_NORTH | 1500000 | Không có nhóm USD | 1250000 | 2000 |
| G_SOUTH | 250000 | 14000 | 500000 | 12000 |
| G_ALL | 1750000 | 14000 | 1750000 | 14000 |

“Không có nhóm USD” khác một dòng USD có amount=0. Fixture không tự tạo tổ hợp node/currency chưa có fact. Nếu dashboard muốn hiển thị 0 cho tổ hợp vắng, đó là quy tắc trình bày riêng, không làm xuất hiện giao dịch hoặc bằng chứng nguồn mới.

Khi chuyển R1→R2:

| Tác động trên NORTH | VND | USD minor |
|---|---:|---:|
| Đưa VN20 ra khỏi NORTH | -500000 | Không phát sinh USD ở VN20 |
| Đưa 0010 vào NORTH | 250000 | 2000 |
| Chênh lệch NORTH | **-250000** | **+2000** so với không có nhóm USD trước đó |

Đây là bridge phân loại, không phải bridge giao dịch mới. SOUTH biến động ngược lại và tổng gốc không đổi.

## 5. Những phép kiểm cấu trúc đi trước roll-up

### 5.1 Danh tính và quan hệ

Kiểm trong **từng hierarchy ID**, không trên một bảng đã bỏ cột version:

1. Node ID không NULL, không rỗng và duy nhất.
2. Type chỉ thuộc miền GROUP/COMPANY của lab.
3. Chính xác một root G_ALL theo hợp đồng của bài.
4. Parent của node không phải root phải tồn tại.
5. Parent phải là GROUP, không phải COMPANY lá.
6. Không self-loop, không chu trình gián tiếp và mọi node phải tới root.
7. Mỗi companyKey có đúng một data node; tập companyKey đúng bốn công ty yêu cầu.
8. Không node GROUP nào giả mang companyKey; không COMPANY nào thiếu companyKey.
9. Mỗi fact ánh xạ được tới đúng một companyKey và data node.
10. Khóa fact đầy đủ và duy nhất; số tiền/currency hợp lệ theo hợp đồng.

Hai tình huống nhiều đường đi cần tách:

- Cùng Node ID xuất hiện ở hai dòng parent khác nhau: vi phạm danh tính node/multiple parents.
- Hai Node ID khác nhau nhưng cùng companyKey: có thể nhìn như hai node hợp lệ về kỹ thuật, nhưng company bị lặp trong cây. Với hợp đồng một đường/công ty của bài, vẫn phải chặn.

Không `DISTINCT` một bảng cạnh để chọn đại một parent. Nếu nghiệp vụ thực sự cần một công ty xuất hiện ở nhiều nhánh, phải có thiết kế sản phẩm khác với quy tắc đo cụ thể, và xác minh khả năng hỗ trợ. Không tự chia đôi số tiền, không lấy nhánh đầu tiên, không bỏ leaf occurrence vì màn hình đã hiển thị được.

### 5.2 Đóng bắc cầu và grain của bảng đóng góp

Với bốn công ty và đường ba node, closure lab gồm **12 cặp company–ancestor**, kể cả bản thân leaf. Khi chín fact được gắn vào từng node trên đường đi, có **27 dòng đóng góp**. Đây không phải 27 chứng từ mới.

- Grain fact: một dòng chứng từ.
- Grain closure: một công ty với một ancestor trong một hierarchy.
- Grain contribution: một khóa fact với một ancestor trong một hierarchy.
- Grain tổng: hierarchy/node/currency, cùng snapshot và góc nhìn đã chốt.

Chỉ cộng các contribution của **một node** để tính số cho node đó. Cộng tất cả root, khối và leaf cùng nhau đếm mỗi fact ba lần ở cây cân bằng này. Với cây khác độ sâu, hệ số đếm không còn cố định, càng không thể chữa bằng chia ba.

### 5.3 Phải đối chiếu cả tập khóa lẫn payload

Root VND=1750000 và USD=14000 không chứng minh đúng membership. Dùng R1 cho báo cáo PRO_FORMA_NOV vẫn giữ đúng hai tổng gốc nhưng NORTH và SOUTH sai. Mất F04 vẫn giữ tổng tiền ở mọi node đang có. Tương tự, đổi company của hai dòng có số tiền bù nhau có thể giữ một số tổng mà làm sai drill-down.

Giữ chuẩn độc lập gồm: tập khóa fact, companyKey của mỗi fact, parent của mỗi company ở mỗi phiên bản, tập đường đi và tổng theo node/currency. Không lấy chính kết quả cây đang kiểm làm oracle, và không chỉ so số dòng sau một phép DISTINCT.

### 5.4 Luồng quyết định từ hợp đồng đến cổng công bố

Sơ đồ là trình tự kiểm chứng của lab, không phải lệnh cấu hình trên tenant. Cổng ngày/phiên bản và cổng audience được giữ riêng để một cây tính đúng không bị dùng sai báo cáo hoặc sai người xem.

```mermaid
flowchart TD
    A["Chốt mục đích snapshot fact và audience"] --> B["Giữ đủ khóa company node và hierarchy"]
    B --> C["Chọn đúng cấu trúc theo ngày tham chiếu"]
    C --> D{"Có đúng một ứng viên được duyệt?"}
    D -- Không --> H["HOLD hoặc UNKNOWN và giữ bằng chứng"]
    D -- Có --> E["Kiểm root parent cycle và company occurrence"]
    E --> F{"Mỗi leaf có đúng một đường hợp lệ?"}
    F -- Không --> H
    F -- Có --> G["So khóa fact payload và path độc lập"]
    G --> I["Roll-up riêng từng node và currency"]
    I --> J["Giải thích bridge original và pro forma"]
    J --> K{"Đủ cổng dữ liệu runtime và audience?"}
    K -- Chưa --> L["PASS riêng fixture và HOLD phát hành"]
    K -- Đủ --> M["Trình chủ báo cáo quyết định đúng phạm vi"]
    H --> L
```

## 6. Oracle JavaScript tự chứa, chỉ trong bộ nhớ

Mã sau là mô hình kiểm chứng của lab, không dùng API hay cú pháp hierarchy runtime của SAP. Nó cố ý **từ chối** cấu trúc không thuộc hợp đồng, không cố thực hiện cycle handling, many-parent allocation hay sửa dữ liệu. Không có thao tác file, network, process hoặc database trong khối mã.

Chuẩn expected được nhập độc lập từ phép tính mục 4, không sinh từ rollup đang kiểm. Các ca âm được chạy trên bản sao riêng; không cộng dồn lỗi giữa ca.

```javascript
'use strict';
const assert = (x, m) => { if (!x) throw new Error(m); };
const clone = x => JSON.parse(JSON.stringify(x));
const same = (a,b) => JSON.stringify(a) === JSON.stringify(b);
const companyKey = x => [x.system,x.client,x.company].join('/');
const factKey = x => JSON.stringify([
  x.system,x.client,x.ledger,x.company,x.fiscalYear,x.document,x.item
]);
const companies = [
  {key:'S4A/100/VN10',node:'C_S4A_100_VN10',name:'Công ty Miền Bắc'},
  {key:'S4A/100/VN20',node:'C_S4A_100_VN20',name:'Công ty Dịch vụ'},
  {key:'S4A/100/TH10',node:'C_S4A_100_TH10',name:'Công ty Thị trường'},
  {key:'S4A/100/0010',node:'C_S4A_100_0010',name:'Công ty Dịch vụ'}
];
const directory = [
  {id:'ORG_R1',family:'ORG_REPORTING',from:'2026-01-01',to:'2026-06-30',state:'APPROVED'},
  {id:'ORG_R2',family:'ORG_REPORTING',from:'2026-07-01',to:'2026-12-31',state:'APPROVED'}
];
function selectHierarchy(dirs, family, date) {
  assert(/^\d{4}-\d{2}-\d{2}$/.test(date),'DATE_FORMAT');
  assert(new Set(dirs.map(x=>x.id)).size===dirs.length,'DIRECTORY_ID');
  const found=dirs.filter(x=>x.family===family && x.state==='APPROVED' &&
    x.from<=date && date<=x.to);
  assert(found.length===1,'DIRECTORY_SELECTION');
  return found[0].id;
}
function makeGraph(version) {
  assert(['ORG_R1','ORG_R2'].includes(version),'UNKNOWN_VERSION');
  const parents=version==='ORG_R1'
    ? ['G_NORTH','G_NORTH','G_SOUTH','G_SOUTH']
    : ['G_NORTH','G_SOUTH','G_SOUTH','G_NORTH'];
  return [
    {node:'G_ALL',parent:null,type:'GROUP',company:null},
    {node:'G_NORTH',parent:'G_ALL',type:'GROUP',company:null},
    {node:'G_SOUTH',parent:'G_ALL',type:'GROUP',company:null},
    ...companies.map((c,i)=>({node:c.node,parent:parents[i],type:'COMPANY',company:c.key}))
  ];
}
const raw=[
 ['F01','000001','VN10','VND',1200000],
 ['F02','000002','VN10','VND',-200000],
 ['F03','000003','VN20','VND',500000],
 ['F04','000004','VN20','VND',0],
 ['F05','000005','TH10','USD',12500],
 ['F06','000006','TH10','USD',-500],
 ['F07','000007','0010','VND',300000],
 ['F08','000008','0010','USD',2000],
 ['F09','000009','0010','VND',-50000]
];
const facts=raw.map(([id,document,company,currency,signedMinor])=>({
 id,system:'S4A',client:'100',ledger:'0L',company,fiscalYear:'2026',
 document,item:'001',period:'2026-06',currency,signedMinor
}));
function validateGraph(graph) {
  const byNode=new Map();
  const byCompany=new Map();
  for (const x of graph) {
    assert(typeof x.node==='string' && x.node.length>0,'NODE_KEY');
    assert(!byNode.has(x.node),'DUPLICATE_NODE');
    assert(['GROUP','COMPANY'].includes(x.type),'NODE_TYPE');
    assert(x.parent===null || (typeof x.parent==='string' && x.parent.length>0),'PARENT_KEY');
    if (x.type==='COMPANY') {
      assert(companies.some(c=>c.key===x.company),'COMPANY_DOMAIN');
      assert(!byCompany.has(x.company),'COMPANY_OCCURRENCE');
      byCompany.set(x.company,x.node);
    } else assert(x.company===null,'GROUP_COMPANY_FIELD');
    byNode.set(x.node,x);
  }
  const roots=graph.filter(x=>x.parent===null);
  assert(roots.length===1 && roots[0].node==='G_ALL' && roots[0].type==='GROUP','ROOT_COUNT');
  for (const x of graph) if (x.parent!==null) {
    assert(byNode.has(x.parent),'ORPHAN');
    assert(byNode.get(x.parent).type==='GROUP','PARENT_IS_LEAF');
  }
  // Traverse every node, including disconnected components: a root alone is not enough.
  for (const start of graph) {
    const seen=new Set(); let x=start;
    while (x!==undefined) {
      assert(!seen.has(x.node),'CYCLE'); seen.add(x.node);
      if (x.parent===null) { assert(x.node==='G_ALL','WRONG_ROOT'); break; }
      x=byNode.get(x.parent);
    }
  }
  assert(byCompany.size===companies.length &&
    companies.every(c=>byCompany.has(c.key)),'COMPANY_COVERAGE');
  return {byNode,byCompany};
}
function validateFacts(rows) {
  const keys=new Set();
  for (const f of rows) {
    const parts=[f.system,f.client,f.ledger,f.company,f.fiscalYear,f.document,f.item];
    assert(parts.every(v=>typeof v==='string' && v.length>0),'FACT_KEY');
    const k=factKey(f); assert(!keys.has(k),'DUPLICATE_FACT'); keys.add(k);
    assert(f.system==='S4A' && f.client==='100' && f.ledger==='0L' &&
      f.fiscalYear==='2026' && f.period==='2026-06','FACT_SCOPE');
    assert(companies.some(c=>c.key===companyKey(f)),'UNKNOWN_COMPANY');
    assert(['VND','USD'].includes(f.currency),'CURRENCY');
    assert(Number.isSafeInteger(f.signedMinor),'AMOUNT');
  }
}
function pathFor(company, checked) {
  let node=checked.byCompany.get(company); assert(node!==undefined,'UNKNOWN_COMPANY');
  const path=[];
  while (node!==null) {
    path.push(node); node=checked.byNode.get(node).parent;
  }
  return path;
}
function rollup(graph, rows) {
  const checked=validateGraph(graph); validateFacts(rows);
  const sums=new Map(),counts=new Map(),contributions=[];
  for (const f of rows) {
    for (const node of pathFor(companyKey(f),checked)) {
      const group=node+'|'+f.currency;
      sums.set(group,(sums.get(group)??0)+f.signedMinor);
      counts.set(node,(counts.get(node)??0)+1);
      contributions.push({key:factKey(f),node,currency:f.currency,amount:f.signedMinor});
    }
  }
  return {sums,counts,contributions};
}
function sortedMap(m) { return Object.fromEntries([...m].sort(([a],[b])=>a.localeCompare(b))); }
function groupOnly(result) {
  return sortedMap(new Map([...result.sums].filter(([k])=>k.startsWith('G_'))));
}
function rootOnly(result) {
  return sortedMap(new Map([...result.sums].filter(([k])=>k.startsWith('G_ALL|'))));
}
function diffFacts(expected, actual) {
  validateFacts(expected); validateFacts(actual);
  const e=new Map(expected.map(x=>[factKey(x),x]));
  const a=new Map(actual.map(x=>[factKey(x),x]));
  const payload=x=>JSON.stringify([x.period,x.currency,x.signedMinor]);
  return {
    missing:[...e.keys()].filter(k=>!a.has(k)).length,
    extra:[...a.keys()].filter(k=>!e.has(k)).length,
    changed:[...e.keys()].filter(k=>a.has(k) && payload(e.get(k))!==payload(a.get(k))).length
  };
}
function expectError(fn, code) {
  let found=''; try { fn(); } catch(e) { found=e.message; }
  assert(found===code,'EXPECTED_'+code+'_GOT_'+found);
}
const expectedR1={
 'G_ALL|USD':14000,'G_ALL|VND':1750000,'G_NORTH|VND':1500000,
 'G_SOUTH|USD':14000,'G_SOUTH|VND':250000
};
const expectedR2={
 'G_ALL|USD':14000,'G_ALL|VND':1750000,'G_NORTH|USD':2000,
 'G_NORTH|VND':1250000,'G_SOUTH|USD':12000,'G_SOUTH|VND':500000
};
const r1=rollup(makeGraph('ORG_R1'),facts);
const r2=rollup(makeGraph('ORG_R2'),facts);
const expectedPathsR1={
 'S4A/100/VN10':['C_S4A_100_VN10','G_NORTH','G_ALL'],
 'S4A/100/VN20':['C_S4A_100_VN20','G_NORTH','G_ALL'],
 'S4A/100/TH10':['C_S4A_100_TH10','G_SOUTH','G_ALL'],
 'S4A/100/0010':['C_S4A_100_0010','G_SOUTH','G_ALL']
};
const expectedPathsR2={
 'S4A/100/VN10':['C_S4A_100_VN10','G_NORTH','G_ALL'],
 'S4A/100/VN20':['C_S4A_100_VN20','G_SOUTH','G_ALL'],
 'S4A/100/TH10':['C_S4A_100_TH10','G_SOUTH','G_ALL'],
 'S4A/100/0010':['C_S4A_100_0010','G_NORTH','G_ALL']
};
function checkPaths(graph,expected) {
 const checked=validateGraph(graph);
 const actual=Object.fromEntries(companies.map(c=>[c.key,pathFor(c.key,checked)]));
 assert(same(actual,expected),'PATH_MEMBERSHIP');
}
checkPaths(makeGraph('ORG_R1'),expectedPathsR1);
checkPaths(makeGraph('ORG_R2'),expectedPathsR2);
const swappedMapping=makeGraph('ORG_R1');
[swappedMapping[3].company,swappedMapping[4].company]=
 [swappedMapping[4].company,swappedMapping[3].company];
assert(same(groupOnly(rollup(swappedMapping,facts)),expectedR1),'SAME_REGION_TOTALS');
expectError(()=>checkPaths(swappedMapping,expectedPathsR1),'PATH_MEMBERSHIP');
assert(same(groupOnly(r1),expectedR1),'R1_GROUP_TOTALS');
assert(same(groupOnly(r2),expectedR2),'R2_GROUP_TOTALS');
assert(same(rootOnly(r1),rootOnly(r2)),'ROOT_INVARIANT');
assert(r1.counts.get('G_ALL')===9 && r2.counts.get('G_ALL')===9,'NINE_FACTS');
assert(r1.counts.get('G_NORTH')===4 && r1.counts.get('G_SOUTH')===5,'R1_COUNTS');
assert(r2.counts.get('G_NORTH')===5 && r2.counts.get('G_SOUTH')===4,'R2_COUNTS');
assert(r1.contributions.length===27 && r2.contributions.length===27,'CONTRIBUTIONS');
const checked=validateGraph(makeGraph('ORG_R2'));
const closure=companies.flatMap(c=>pathFor(c.key,checked).map(node=>({company:c.key,node})));
assert(closure.length===12,'CLOSURE');
assert(new Set(closure.map(x=>x.company+'|'+x.node)).size===12,'CLOSURE_UNIQUE');
assert(selectHierarchy(directory,'ORG_REPORTING','2026-06-30')==='ORG_R1','JUNE_END');
assert(selectHierarchy(directory,'ORG_REPORTING','2026-07-01')==='ORG_R2','JULY_BEGIN');
assert(selectHierarchy(directory,'ORG_REPORTING','2026-11-30')==='ORG_R2','NOVEMBER');
expectError(()=>selectHierarchy(directory,'ORG_REPORTING','2027-01-01'),'DIRECTORY_SELECTION');
const overlap=clone(directory); overlap[0].to='2026-07-01';
expectError(()=>selectHierarchy(overlap,'ORG_REPORTING','2026-07-01'),'DIRECTORY_SELECTION');
const gap=clone(directory); gap[1].from='2026-07-02';
expectError(()=>selectHierarchy(gap,'ORG_REPORTING','2026-07-01'),'DIRECTORY_SELECTION');
const duplicate=makeGraph('ORG_R2'); duplicate.push({...duplicate[3],parent:'G_SOUTH'});
expectError(()=>validateGraph(duplicate),'DUPLICATE_NODE');
const occurrence=makeGraph('ORG_R2'); occurrence.push({...occurrence[3],node:'C_ALIAS',parent:'G_SOUTH'});
expectError(()=>validateGraph(occurrence),'COMPANY_OCCURRENCE');
const orphan=makeGraph('ORG_R2'); orphan[3].parent='G_MISSING';
expectError(()=>validateGraph(orphan),'ORPHAN');
const cycle=makeGraph('ORG_R2'); cycle[1].parent='G_LOOP';
cycle.push({node:'G_LOOP',parent:'G_NORTH',type:'GROUP',company:null});
expectError(()=>validateGraph(cycle),'CYCLE');
const secondRoot=makeGraph('ORG_R2'); secondRoot[1].parent=null;
expectError(()=>validateGraph(secondRoot),'ROOT_COUNT');
const missingCompany=makeGraph('ORG_R2').filter(x=>x.company!=='S4A/100/VN20');
expectError(()=>validateGraph(missingCompany),'COMPANY_COVERAGE');
const parentLeaf=makeGraph('ORG_R2'); parentLeaf[1].parent='C_S4A_100_0010';
expectError(()=>validateGraph(parentLeaf),'PARENT_IS_LEAF');
expectError(()=>validateGraph([...makeGraph('ORG_R1'),...makeGraph('ORG_R2')]),'DUPLICATE_NODE');
expectError(()=>rollup(makeGraph('ORG_R2'),[...facts,{...facts[0]}]),'DUPLICATE_FACT');
const unknown=clone(facts); unknown[0].company='G_ALL';
expectError(()=>rollup(makeGraph('ORG_R2'),unknown),'UNKNOWN_COMPANY');
const missingZero=facts.filter(x=>x.id!=='F04');
const rz=rollup(makeGraph('ORG_R2'),missingZero);
assert(same(sortedMap(rz.sums),sortedMap(r2.sums)),'ZERO_LOSS_TOTALS_UNCHANGED');
assert(same(diffFacts(facts,missingZero),{missing:1,extra:0,changed:0}),'ZERO_LOSS_KEY');
assert(!same(groupOnly(r1),expectedR2),'WRONG_VERSION_REGIONS');
assert(!r1.sums.has('G_NORTH|USD'),'NO_USD_GROUP_IS_NOT_ZERO_FACT');
const allLevels=r2.contributions.reduce((m,c)=>{
  m[c.currency]=(m[c.currency]??0)+c.amount;return m;
},{});
assert(same(allLevels,{VND:5250000,USD:42000}),'ALL_LEVELS_TRIPLE_COUNT');
const labels=companies.map(c=>c.name);
assert(new Set(labels).size===3 && new Set(companies.map(c=>c.key)).size===4,'LABEL_NOT_KEY');
const permitted=facts.filter(f=>['VN10','0010'].includes(f.company));
const uNorth=rollup(makeGraph('ORG_R2'),permitted);
assert(uNorth.counts.get('G_ALL')===5 && uNorth.sums.get('G_ALL|VND')===1250000 &&
 uNorth.sums.get('G_ALL|USD')===2000,'AUTHORIZED_SUBSET_ONLY');
console.log('R1',JSON.stringify(groupOnly(r1)));
console.log('R2',JSON.stringify(groupOnly(r2)));
console.log('facts=9 nodesPerVersion=7 closure=12 contributions=27');
console.log('zeroLoss: missing=1 extra=0 changed=0; all currency totals unchanged');
console.log('ALL_SYNTHETIC_HIERARCHY_ASSERTIONS_PASSED');
```

Kết quả cuối phải có `ALL_SYNTHETIC_HIERARCHY_ASSERTIONS_PASSED`. Hai dòng R1/R2 phải bằng bảng mục 4; các con số 9, 7, 12 và 27 có grain khác nhau nên không được thay thế cho nhau.

### 6.1 Oracle chứng minh gì và chưa chứng minh gì?

Oracle chứng minh các phép tính và cổng từ chối trên **đúng fixture**. Nó chưa chứng minh:

- Dữ liệu nguồn SAP có đúng các khóa và trạng thái đó.
- Metadata Datasphere đã được khai báo đúng và triển khai.
- Consumer chọn đúng hierarchy/reference date trong runtime.
- Node text theo ngôn ngữ, hiệu lực thời gian và alias thực tế đã đúng.
- Root theo audience cuối cùng được bảo vệ đúng quyền.
- Mọi loại hierarchy không cân bằng, nhiều loại node phức tạp hoặc quy tắc phân bổ đều được hỗ trợ.
- Timestamp, directory và fact thật nhất quán xuyên lần refresh.

Hàm chọn ngày kiểm định dạng và các ngày hằng của fixture; nó không phải thư viện xử lý mọi ngày lịch hợp lệ. Cổng chu trình duyệt mọi node của đồ thị hữu hạn để chặn cả thành phần tách rời. Với dữ liệu lớn, cần thiết kế phép kiểm phù hợp và được phép trên nền tảng dữ liệu, không tự lấy toàn bảng về máy hoặc chạy đệ quy không giới hạn chỉ vì ví dụ nhỏ đã chạy được.

### 6.2 Đọc các ca âm theo quyết định nghiệp vụ

| Biến thể độc lập | Cổng bắt lỗi | Ý nghĩa kết luận |
|---|---|---|
| Một leaf Node ID ở hai parent | DUPLICATE_NODE | Chưa có danh tính quan hệ duy nhất; không chọn parent tùy ý |
| Một company có hai occurrence ID | COMPANY_OCCURRENCE | Một công ty đi hai nhánh, vi phạm hợp đồng một đường |
| Parent không tồn tại | ORPHAN | Chưa chứng minh đường tới gốc; không bỏ leaf khỏi report |
| NORTH và LOOP chỉ lẫn nhau | CYCLE | Có chu trình dù vẫn còn G_ALL hợp lệ ở thành phần khác |
| NORTH cũng có parent NULL | ROOT_COUNT | Cấu trúc không còn đúng một gốc đã chốt |
| Bỏ hẳn VN20 khỏi cây | COMPANY_COVERAGE | Fact VN20 chưa được giải trình, kể cả F04 bằng 0 |
| Dùng COMPANY làm parent | PARENT_IS_LEAF | Vi phạm vai trò leaf của hợp đồng |
| Trộn bảy node R1 với bảy node R2 | DUPLICATE_NODE | Hai phiên bản không phải hai phần dữ liệu để cộng |
| Fact lặp khóa hoặc company không biết | DUPLICATE_FACT / UNKNOWN_COMPANY | Dừng trước khi roll-up; chưa đổ lỗi cho hierarchy |
| Chỉ bỏ F04 khỏi readback | Diff thiếu một khóa | Tổng mọi node vẫn đúng nhưng tập chứng từ sai |
| Đổi mapping VN10/VN20 giữa hai leaf cùng NORTH ở R1 | PATH_MEMBERSHIP | Tổng các node nhóm vẫn khớp nhưng company gắn sai Node ID |
| Dùng R1 thay cho R2 | Đối chiếu membership và region totals | Tổng gốc đúng không cho phép PASS phiên bản |
| Cộng mọi cấp cây | 27 contribution thay chín fact | Tăng giả ba lần trong fixture; không được gọi là doanh thu |

## 7. Chuyển thiết kế thành hồ sơ mô hình Datasphere

### 7.1 Trình tự kiểm chứng, không phải lệnh chạy tenant

1. **Chốt sản phẩm:** ghi ORIGINAL_JUNE hoặc PRO_FORMA_NOV, snapshot FACT_JUN_C1, currency/đơn vị và audience dự kiến.
2. **Xác nhận domain:** companyKey từ fact phải mapping đầy đủ tới dimension. Giữ mã nguồn; không dùng description làm key.
3. **Chốt cấu trúc:** chọn external parent-child một cấu trúc hoặc Hierarchy with Directory. Ghi rõ vì sao chọn, capability/phiên bản công cụ và những điều chưa xác minh.
4. **Định nghĩa metadata trên giấy:** key hierarchy/node, parent/child, node type, association tới company/group/directory và text nếu có.
5. **Kiểm dữ liệu:** uniqueness, root, orphan, cycle, company coverage và đúng một occurrence theo hợp đồng.
6. **Lập expected:** bảng leaf/path và tổng node/currency độc lập; kiểm ngày biên và bridge R1→R2.
7. **Lập kế hoạch readback:** phiên bản runtime được duyệt, hierarchy được chọn, reference date, bộ lọc fact, audience và các cài đặt hiển thị cần được ghi cùng lần quan sát.
8. **Tách cổng kết luận:** PASS tính toán mô phỏng không thay PASS dữ liệu thật, quyền, runtime hoặc chấp thuận phát hành báo cáo.

Không có bước nào ở đây cho phép worker của bài tự deploy, mở rộng quyền, thay cây đang được người khác dùng hoặc gửi dữ liệu cho một nhóm mới. Nếu cần kiểm thực tế, người có thẩm quyền phải duyệt đúng phạm vi và phương pháp trước.

### 7.2 Readback cần xem cả bảng lá và trạng thái drill-down

Tài liệu SAP mô tả analytic preview cho phép điều hướng dimension, thay filter/variable và xem tổng. Có tùy chọn zero suppression; export còn phụ thuộc bảo vệ của model. Do đó một ảnh cây đang đóng hoặc một file xuất chưa biết filter không đủ làm chuẩn độc lập. [SAP: Preview Data in an Analytic Model](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Modeling-Data-in-the-Data-Builder/preview-data-in-an-analytic-model-9f1fa73.md)

Hồ sơ dự kiến nên ghi:

| Bằng chứng | Điều phải đọc được | Không được suy diễn |
|---|---|---|
| Manifest fact | Snapshot, kỳ, source/client/ledger và đủ khóa | Giờ mở preview không phải mốc nguồn |
| Metadata hierarchy | ID cấu trúc, mapping và version định nghĩa | Tên business giống nhau không chứng minh cùng cấu trúc |
| Lựa chọn consumer | Đúng hierarchy, ref date, filter và variable | Hiện tại mặc định luôn là ngày báo cáo cần dùng |
| Bảng leaf/detail | Chín khóa, đúng company/payload và F04 hiện diện | Không thấy dòng 0 trên màn hình nghĩa là nguồn không có |
| Tổng từng node/currency | Root cùng khối đúng expected của R1 hoặc R2 | Tổng gốc đúng đủ chứng minh phân loại |
| Audience | Người xem/manifest công ty được phép trong đúng đường tiêu thụ | Root bị giới hạn là toàn bộ tổ chức |
| Lịch sử kết luận | R1 original và R2 pro forma là hai hồ sơ riêng | Có kết quả R2 thì thay được lịch sử R1 |

Không yêu cầu tắt bảo vệ export hoặc lấy dữ liệu ngoài quyền để hoàn thành phép kiểm. Nếu đường đọc cần thiết không được phép, ghi phần chưa quan sát và nhờ đúng chủ dữ liệu xác nhận bằng chứng tối thiểu.

### 7.3 Phân cấp trình bày không tự cấp quyền

Sơ đồ tổ chức và quyền đọc là hai hợp đồng khác nhau. Tài liệu SAP có các dạng Data Access Control, kể cả hierarchy-based, nhưng cần cấu hình và đường tiêu thụ được kiểm đúng phạm vi; không suy ra quyền chỉ từ việc công ty nằm dưới một node. [SAP: Securing Data with Data Access Controls](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Integrating-data-and-managing-spaces/Data-Access-Control/securing-data-with-data-access-controls-a032e51.md)

Trong ca tổng hợp `U_NORTH_R2`, manifest được phép chỉ gồm VN10 và 0010. Có năm fact; root trong phạm vi đó là VND1250000 và USD2000 minor. Nó khớp NORTH của R2, nhưng **không phải** root của toàn bộ bốn công ty. Không so root này với VND1750000/USD14000 rồi khẳng định lỗi nạp, và không đổi quyền để làm hai tổng bằng nhau.

Ngược lại, việc một người nhìn thấy root đầy đủ trong công cụ thiết kế không chứng minh consumer cuối cũng được hoặc phải được nhìn thấy như vậy. Bài chỉ mô phỏng một tập đã cho; nó không triển khai hay nghiệm thu DAC.

## 8. Sản phẩm mẫu: hồ sơ ORG-REPORT-04

### 8.1 Từ đầu vào đến kết luận

Chủ báo cáo muốn so sánh cách tổ chức mới phân loại số liệu tháng 6, nhưng không thay bản ORIGINAL_JUNE đã phát hành. Bộ đầu vào có FACT_JUN_C1, bốn companyKey, hai version được duyệt và quy tắc mỗi công ty có đúng một đường tới gốc. Đầu ra cần giao là:

- Bảng membership R1/R2 với hai thay đổi VN20 và 0010.
- Kết quả cấu trúc từng version: bảy node, một root, bốn company, không orphan/cycle/lặp occurrence.
- Chi tiết chín khóa fact và bảng tổng root/NORTH/SOUTH theo currency.
- Bridge phân loại giải thích chênh lệch NORTH VND −250000 và USD +2000.
- Biên bản phân biệt PASS fixture, phạm vi pro forma và phần runtime chưa kiểm.

Thiết kế chọn các quyết định sau:

| Quyết định | Vì sao chọn | Lỗi được tránh |
|---|---|---|
| Chốt company là data node, group không nhận fact | Giữ grain và đường cộng đo được | Vừa có số nhóm nhập sẵn, vừa cộng lại số con |
| Giữ hierarchy ID trong quan hệ | R1/R2 dùng lại node ID nhưng là hai cấu trúc | Trộn hai phiên bản rồi nhân membership |
| Tách ref date khỏi fact period | Cần so tổ chức mới trên cùng fact tháng 6 | Gọi pro forma tháng 6 là doanh thu tháng 11 |
| So cả path và tổng node/currency | Tổng gốc bất biến khi đổi nhánh | Ký PASS chỉ vì root khớp |
| Giữ khóa công ty và nhãn riêng | Hai công ty cùng tên, một mã có số 0 đầu | Gộp company do trùng tên hoặc mất định danh |

Nhánh ngoại lệ quan trọng: nếu directory không có đúng một ứng viên ngày 01/07, kết luận chọn cấu trúc là HOLD dù phép tính R2 có vẻ hợp lý. Nếu một leaf mất đường tới gốc, giữ fact trong bằng chứng lỗi; không loại khỏi mẫu số hoặc gắn về ALL bằng một mapping đoán. Nếu consumer chỉ có manifest hai công ty, tạo expected cho đúng manifest đó thay vì dùng tổng toàn bộ.

### 8.2 Phiếu kết luận có thể kiểm tra lại

```text
Evidence: ORG-REPORT-04 / SYNTHETIC / IN_MEMORY
Fact snapshot: FACT_JUN_C1; period=2026-06; S4A/100/0L
Fact key: system+client+ledger+company+fiscalYear+document+item
Fact rows/distinct keys: 9/9; zero amount key F04 retained
Company domain: 4 source-qualified companies
View A: ORIGINAL_JUNE; refDate=2026-06-30; hierarchy=ORG_R1
View B: PRO_FORMA_NOV; refDate=2026-11-30; hierarchy=ORG_R2
Each hierarchy: 7 nodes; 1 root; 4 company occurrences
Root A and B: VND=1750000; USD=14000 minor
NORTH A: VND=1500000; USD group absent
NORTH B: VND=1250000; USD=2000 minor
SOUTH A: VND=250000; USD=14000 minor
SOUTH B: VND=500000; USD=12000 minor
Membership change: VN20 NORTH->SOUTH; 0010 SOUTH->NORTH
Structure / arithmetic / fixture key checks: PASS
SAP metadata / runtime / final-audience validation: NOT_EXECUTED
Publication: HOLD until authorized evidence and report-owner approval
Original June report: not overwritten
```

Phiếu này không phải giấy chấp thuận đưa pro forma vào một báo cáo thật. Nó là sản phẩm thiết kế có thể tái lập từ dữ kiện lab. Nếu muốn vận hành thật, còn cần thông tin bản định nghĩa triển khai, quyền và đường đọc consumer, lựa chọn hierarchy/ngày thực tế, ảnh nguồn tương ứng và người chịu trách nhiệm xác nhận.

### 8.3 Tiêu chí nghiệm thu của bộ sản phẩm

Chuỗi đầu-cuối của ORG-REPORT-04 là: chốt FACT_JUN_C1 và hợp đồng một đường/công ty → chọn R1/R2 theo đúng câu hỏi → kiểm cấu trúc từng version → đối chiếu chín khóa fact và path → tính bảng node/currency cùng bridge → lập phiếu mục 8.2 → giữ cổng phát hành cho tới khi có bằng chứng được phép. Không bỏ qua bước kiểm leaf chỉ vì tổng gốc R1/R2 bằng nhau.

| Given — Dữ kiện | When — Phép kiểm trên fixture | Then — Kết luận và giới hạn |
|---|---|---|
| FACT_JUN_C1 và ORIGINAL_JUNE, refDate 30/06/2026 | Chọn đúng ORG_R1 rồi kiểm graph, path, fact và tổng | 9 khóa fact; 7 node; 12 closure; 27 contribution; NORTH VND1500000, SOUTH VND250000/USD14000 minor; root VND1750000/USD14000 minor; PASS fixture R1 |
| Cùng fact nhưng PRO_FORMA_NOV, refDate 30/11/2026 | Chọn ORG_R2, đối chiếu membership và bridge với R1 | VN20 sang SOUTH, 0010 sang NORTH; NORTH VND1250000/USD2000, SOUTH VND500000/USD12000 minor; root bất biến; không ghi đè original |
| Root và các tổng nhóm đều khớp nhưng mapping hai company cùng NORTH bị đổi | So path theo companyKey với expected độc lập | PATH_MEMBERSHIP không đạt; HOLD membership, không lấy tổng khớp để xác nhận leaf đúng |
| Một readback không còn F04 | So khóa hai phía trước khi xem bảng tổng | Thiếu 1 khóa, còn 8 fact và 24 contribution dù tiền không đổi; HOLD độ đầy đủ |
| Directory chồng/hở hiệu lực hoặc graph có orphan/cycle/occurrence lặp | Kiểm lựa chọn đúng một ứng viên và mọi đường tới root | Giữ HOLD/UNKNOWN, lưu khóa và owner xử lý; không tự chọn MAX ID, chia tiền hay gắn root đoán |
| Fixture PASS nhưng thiếu consumer selection, runtime hoặc audience | Đối chiếu hồ sơ bằng chứng và phạm vi được phép | Ghi NOT_EXECUTED/UNKNOWN cho cổng chưa kiểm và HOLD phát hành; không mở quyền hay triển khai để tự tạo xác nhận |

Các tiêu chí trên dùng đúng các ca độc lập của oracle; một lỗi ở ca readback không được sửa bằng cách thay snapshot chuẩn hoặc đổi audience cho khớp. Nếu phiên bản tổ chức được chủ nguồn sửa, tạo hồ sơ mới liên kết hồ sơ cũ và chạy lại các cổng liên quan, không đổi kết luận của một lần quan sát đã lưu.

## Lỗi thường gặp và cách sửa

| Cách làm sai | Hệ quả cụ thể | Cách xử lý theo hợp đồng bài |
|---|---|---|
| Dùng tên công ty làm leaf key | VN20 và 0010 bị gộp vì cùng tên Dịch vụ | Giữ companyKey đủ miền nguồn, text chỉ để hiển thị |
| Cast company 0010 sang số | Không còn đối chiếu nguyên định danh | Giữ chuỗi raw và mapping một-một có kiểm |
| UNION R1/R2 trước khi chọn | Hai cây cùng chứa toàn bộ fact | Chọn hierarchy ID/ngày trước; giữ hai kết quả so sánh riêng |
| Thấy một root là đủ | Chu trình ở thành phần tách rời vẫn tồn tại | Duyệt/kiểm mọi node và đường tới root |
| Thêm occurrence để một công ty ở hai nhánh | Có thể nhân tiền dù Node ID khác nhau | Chặn theo companyKey và hợp đồng một đường |
| Tự gắn orphan về root | Che dữ liệu tổ chức chưa được chủ nguồn xác nhận | Giữ lỗi và owner, chưa công bố phân cấp |
| Cộng tất cả dòng cây | Fixture tăng VND1750000 thành 5250000 | Giữ grain contribution, chỉ cộng phạm vi node yêu cầu |
| Chỉ kiểm root total | R1 sai với mục tiêu R2 vẫn lọt | Kiểm membership, path, từng khối và currency |
| Dùng zero suppression làm bằng chứng đủ khóa | F04 có thể không hiện trên màn hình | Đối chiếu detail và khóa, ghi cài đặt hiển thị |
| Trộn VND với USD | Con số không còn đơn vị có nghĩa | Nhóm currency và đơn vị trước phép SUM |
| Dùng cây hiện tại cho mọi báo cáo cũ | Lịch sử phân loại bị thay mà không ghi chú | Chốt original/pro forma và reference date rõ |
| Coi hierarchy filter là quyền đọc | Sai audience hoặc lộ phạm vi ngoài yêu cầu | Kiểm riêng hợp đồng quyền và đường consumer |
| Thay mọi phần chưa đọc được bằng 0 | Có vẻ tổng đã khớp nhưng bằng chứng thiếu | Ghi UNKNOWN/HOLD cùng điều kiện bổ sung |

## Bài thực hành

Các ca độc lập. Chỉ tính tay hoặc dùng mảng trong bộ nhớ; không thay dữ liệu thật. Mỗi câu trả lời phải ghi hierarchy ID, snapshot, phạm vi currency và giới hạn kết luận.

### Bài 1. Tính bridge khi giữ nguyên fact

**Đầu vào:** Chín dòng FACT_JUN_C1 và bảng parent R1/R2. Không thêm/xóa chứng từ.

**Đầu ra:** Tính tổng NORTH/SOUTH của mỗi phiên bản theo currency, chênh lệch hai khối, số fact dưới mỗi khối và giải thích vì sao root bất biến nhưng báo cáo theo khối thay đổi. Nêu nhãn nào cần dùng cho phép nhìn R2 trên fact tháng 6.

### Bài 2. Hai kiểu nhiều đường đi

**Đầu vào:** Ca A thêm dòng Node ID C_S4A_100_VN10, parent G_SOUTH vào R2. Ca B giữ node VN10 cũ, thêm C_ALIAS cũng trỏ cùng companyKey S4A/100/VN10 dưới G_SOUTH. Không cộng dồn A/B.

**Đầu ra:** Ghi cổng lỗi của từng ca. Giải thích vì sao tính duy nhất Node ID chưa đủ cho B, và vì sao không được tự chia đôi VND1000000 của VN10 giữa hai khối.

### Bài 3. Một lỗi không đổi bất kỳ tổng tiền nào

**Đầu vào:** Readback R2 không còn F04, các dòng khác giữ nguyên. Không bật chính sách tạo tổ hợp 0 mới.

**Đầu ra:** Nêu số fact/root count, số dòng đóng góp, tổng root/NORTH/SOUTH và số khóa thiếu. Phân biệt mất dòng fact bằng 0 với tổ hợp NORTH/USD vắng trong R1.

### Bài 4. Chọn đúng phiên bản ngày chuyển giao

**Đầu vào:** A sửa ngày kết thúc ORG_R1 thành 2026-07-01; R2 vẫn bắt đầu 2026-07-01. B giữ R1 như ban đầu nhưng sửa R2 bắt đầu 2026-07-02. C giữ directory gốc nhưng hỏi ngày 2027-01-01. Đều dùng hai đầu inclusive, mỗi ca riêng.

**Đầu ra:** Số ứng viên cho ngày 01/07 ở A/B và cho ngày yêu cầu ở C; kết luận cần giữ; danh sách bằng chứng cần chủ cấu trúc xác nhận. Không tự điền khoảng hở hay chọn bản cuối theo ID.

### Bài 5. Một root và một audience khác

**Đầu vào:** R2. Manifest U_NORTH_R2 chỉ cho phép VN10/0010, không có quyền xem TH10/VN20. Người kiểm so sánh root VND1250000/USD2000 với tổng toàn bộ VND1750000/USD14000 và đề nghị mở quyền để kiểm đủ.

**Đầu ra:** Tính số fact và root đúng cho audience; nêu có đủ bằng chứng kết luận mất dữ liệu hay không. Viết một câu phản hồi giữ đúng phạm vi, không yêu cầu bỏ bảo vệ dữ liệu.

### Bài 6. Viết biên bản khi mô phỏng đúng nhưng chưa có runtime

**Đầu vào:** Oracle PASS cho R1/R2. Chưa có ảnh lựa chọn hierarchy/reference date từ consumer thật; chưa xác nhận runtime definition hoặc audience. Chủ báo cáo yêu cầu “xác nhận sẵn sàng phát hành”.

**Đầu ra:** Biên bản ngắn với PASS/HOLD/NOT_EXECUTED đúng cổng; ít nhất bốn loại bằng chứng còn thiếu, một nhánh khi phát hiện orphan và một điều không được làm với báo cáo ORIGINAL_JUNE.

<details>
<summary>Tự đối chiếu sau khi làm sáu bài</summary>

**Bài 1.** R1 NORTH: bốn fact, VND1500000, không có nhóm USD; SOUTH: năm fact, VND250000/USD14000. R2 NORTH: năm fact, VND1250000/USD2000; SOUTH: bốn fact, VND500000/USD12000. NORTH chuyển −250000 VND và nhận 2000 USD minor; SOUTH ngược lại. VN20 chuyển ra và 0010 chuyển vào NORTH. Root vẫn chín fact, VND1750000/USD14000. R2 trên cùng fact tháng 6 mang nhãn PRO_FORMA_NOV, không phải doanh thu tháng 11 hoặc lịch sử original được sửa ngầm.

**Bài 2.** A bị DUPLICATE_NODE; B bị COMPANY_OCCURRENCE. Cả hai vi phạm hợp đồng một công ty/một đường. B không trùng Node ID nhưng công ty vẫn xuất hiện hai lần. Không có trọng số phân bổ hay chấp thuận thay sản phẩm; chia đôi tùy ý là bịa một quy tắc số đo và không giải quyết khả năng hỗ trợ của hierarchy.

**Bài 3.** Còn tám fact/root count tám, 24 contribution ở cây ba cấp. NORTH R2 còn bốn fact, SOUTH vẫn bốn; tất cả tổng tiền và các nhóm node/currency có tiền giữ nguyên. Diff thiếu một khóa F04, thừa 0, sai payload 0; HOLD độ đầy đủ. F04 là một giao dịch tồn tại có giá trị 0. NORTH/USD vắng ở R1 chỉ là không có fact USD trong nhánh đó, không có một chứng từ 0 bị thiếu.

**Bài 4.** A có hai ứng viên 01/07; B không có ứng viên 01/07; C không có ứng viên 2027-01-01. Giữ HOLD/UNKNOWN cho lựa chọn cấu trúc. Cần directory được duyệt, quy tắc ngày biên, ID/phạm vi/mục đích và ngày hiệu lực đúng; nếu có bản sửa thì giữ version/bằng chứng mới. Không tự kéo dài R2, không chọn MAX(id) hay bỏ một dòng trùng để PASS.

**Bài 5.** Có năm fact, root VND1250000/USD2000 minor. So với root đầy đủ là khác audience nên chưa chứng minh lỗi nạp. Có thể trả lời: “Tổng hiện tại khớp manifest hai công ty của U_NORTH_R2; phần toàn bộ tổ chức chưa thuộc phạm vi quan sát này, cần expected hoặc xác nhận của người có quyền cho đúng audience, không mở quyền chỉ để làm tổng bằng nhau.”

**Bài 6.** PASS cấu trúc/phép tính/khóa của fixture, SAP runtime NOT_EXECUTED, phát hành HOLD. Cần ít nhất: bản định nghĩa triển khai/mapping; hierarchy ID và ref date đang chọn; snapshot/filter fact cùng mốc; readback chi tiết và tổng; audience/đường tiêu thụ; chủ báo cáo xác nhận pro forma. Có orphan thì giữ khóa và owner xử lý, không loại fact hoặc gắn root đoán. Không ghi đè ORIGINAL_JUNE bằng kết quả PRO_FORMA_NOV.

</details>

## Câu hỏi tự kiểm tra

Tự trả lời ngắn trước khi mở gợi ý. Các câu hỏi đánh giá lý do thiết kế, không yêu cầu chạy SAP.

1. Vì sao chuyển semantic usage sang Hierarchy hoặc Dimension chưa đủ chứng minh dữ liệu tổ chức đúng?
2. Trong lab, điều kiện “Node ID duy nhất” và “companyKey có đúng một occurrence” bảo vệ hai điều gì khác nhau?
3. Vì sao grain contribution phải chứa ancestor, trong khi grain fact không chứa ancestor? Nếu cây không cân bằng, có thể sửa cộng trùng bằng cách chia tổng cho một hằng số không?
4. Một người gọi PRO_FORMA_NOV là “doanh thu tháng 11”. Thông tin nào trong hợp đồng chứng minh cách gọi đó sai và cần giữ nhãn gì?
5. Vì sao không có nhóm NORTH/USD ở R1 khác với một dòng NORTH/USD có số tiền 0? Zero suppression có cho phép kết luận một khóa fact không tồn tại không?
6. Nếu công ty có khóa gồm system/client/company nhưng công cụ không hỗ trợ level-based nhiều khóa, có được bỏ system/client để dùng màn hình đó không?
7. Vì sao tổng root trong audience cuối phải có expected riêng, kể cả khi cấu trúc và phép cộng toàn bộ đã PASS trong bộ nhớ?

<details>
<summary>Đáp án gợi ý cho 7 câu hỏi tự kiểm tra</summary>

**Câu 1.** Semantic usage mô tả vai trò mô hình để công cụ xử lý, không tự xác nhận uniqueness, coverage, ngày hiệu lực hay đúng mapping. Cần kiểm dữ liệu và đường consumer riêng; fixture đúng cũng chưa chứng minh metadata/runtime đã triển khai.

**Câu 2.** Uniqueness Node ID chặn một danh tính node có nhiều bản quan hệ, như cùng ID VN10 ở hai parent. Company occurrence chặn hai ID khác nhau cùng đại diện một công ty, nên một công ty vẫn có thể bị lặp dù từng Node ID riêng lẻ duy nhất.

**Câu 3.** Một fact góp cho từng ancestor trên đường đi nên contribution cần khóa fact và ancestor trong cùng hierarchy; fact vẫn chỉ là một giao dịch. Cộng contribution của mọi cấp làm trùng. Cây không cân bằng có số ancestor mỗi leaf khác nhau, vì vậy chia một hằng số không khôi phục được phép đo; phải chọn đúng node/grain trước khi cộng.

**Câu 4.** Fact snapshot vẫn là FACT_JUN_C1, period 2026-06. Ngày 30/11 chỉ chọn cấu trúc ORG_R2 để phân loại lại fact tháng 6; nhãn phải giữ PRO_FORMA_NOV và giới hạn so sánh quản trị, không thay ORIGINAL_JUNE đã phát hành.

**Câu 5.** Nhóm vắng nghĩa là không có fact USD đi qua NORTH trong R1; dòng 0 là một quan sát có định danh nhưng giá trị bằng 0. Zero suppression chỉ thay cách hiển thị, không chứng minh vắng khóa; phải đối chiếu detail và expected như ca F04.

**Câu 6.** Không. Bỏ miền nguồn có thể gộp các công ty khác nhau. Chọn dạng hỗ trợ khóa đầy đủ, hoặc thiết kế khóa đại diện với mapping một-một được chứng minh và vẫn giữ khóa nguồn; chưa đủ điều kiện thì HOLD, không sửa định danh để chiều theo công cụ.

**Câu 7.** Audience quyết định tập fact được phép quan sát, không phải một lỗi cấu trúc. Root của U_NORTH_R2 chỉ phủ VN10/0010 và khác tổng bốn công ty; đối chiếu khác phạm vi không chứng minh mất dữ liệu. Cần manifest/quyền và readback đúng đường tiêu thụ, không mở rộng quyền để ép tổng bằng nhau.

</details>

## Checklist nghiệm thu

- [ ] Mục đích ORG_REPORTING được tách khỏi hợp nhất kế toán; fact snapshot, kỳ và audience được chốt trước.
- [ ] Company key giữ system/client/company, mã 0010 dạng chuỗi; label không thay khóa.
- [ ] Đã chọn dạng hierarchy theo điều kiện khóa/capability được kiểm, không bỏ khóa để dùng level-based.
- [ ] Hierarchy ID đi cùng node/parent, node type và directory; GROUP không giả mang company key hoặc nhận thêm fact.
- [ ] Ngày tham chiếu chọn đúng một cấu trúc được duyệt; ngày biên, overlap và gap có kết luận riêng.
- [ ] Mỗi version có đủ bốn company, đúng một root và một occurrence/đường mỗi company; orphan, cycle và parent là leaf bị chặn.
- [ ] Chín khóa fact và payload được so hai phía, giữ F04 bằng 0 và dấu của các khoản âm.
- [ ] Closure 12 và contribution 27 được ghi đúng grain; không cộng root, khối và leaf như giao dịch độc lập.
- [ ] Tổng node/currency và path khớp expected R1/R2; VND/USD không bị trộn và nhóm vắng không bị coi là fact 0.
- [ ] Bridge VN20/0010 giải thích chênh lệch NORTH −250000 VND/+2000 USD minor; original và pro forma giữ hai hồ sơ.
- [ ] Consumer selection, reference date, filter/variable, zero suppression và audience có bằng chứng đúng lần quan sát; thiếu thì UNKNOWN/HOLD.
- [ ] Phiếu tách PASS fixture khỏi metadata/runtime/phát hành; không lộ dữ liệu thật, tự đổi quyền, deploy hoặc ghi đè ORIGINAL_JUNE.

## 9. Điều cần giữ khi mang thiết kế ra khỏi lab

Một hierarchy hữu ích phải cho phép giải thích **từng lá đi đâu và vì sao**. Bốn công ty, bảy node hay một root chỉ là các số đếm cấu trúc; chúng không thay cho việc kiểm đúng công ty, đúng snapshot, đúng ngày và đúng người xem. Cũng không có một kiểm tra tổng gốc nào thay được tất cả các kiểm soát đó.

Sản phẩm hoàn chỉnh của bài là đặc tả cây, fixture có chuẩn độc lập, kết quả ca âm và biên bản có giới hạn. Trước khi áp dụng thật, xác minh lại tài liệu đúng release, loại space, hình thức hierarchy và client tiêu thụ. Bất kỳ bước cấu hình, deploy, sửa quyền, đọc dữ liệu thật hoặc công bố báo cáo nào đều nằm ngoài phép thực hành trong bộ nhớ này.

## Tài liệu tham khảo

Các nguồn dưới là tài liệu chính thức SAP, được mở và đối chiếu ngày **17/12/2026**. Chúng xác minh khả năng công cụ; công ty, ORG_R1/R2, khoảng ngày, công thức kiểm soát và oracle trong bài là thiết kế học tập, không phải dữ liệu kiểm thử hay schema mặc định do SAP cung cấp.

1. [Add a Hierarchy to a Dimension](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Modeling-Data-in-the-Data-Builder/add-a-hierarchy-to-a-dimension-218b7e6.md): dạng hierarchy, điều kiện khóa, giới hạn multiple parents/unassigned members/cycle handling và level-based nhiều khóa.
2. [Create an External Hierarchy for Drill-Down](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Modeling-Data-in-the-Data-Builder/create-an-external-hierarchy-for-drill-down-dbac7a8.md): entity hierarchy riêng, parent/child và vai trò khóa child.
3. [Create a Hierarchy with Directory](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Modeling-Data-in-the-Data-Builder/create-a-hierarchy-with-directory-36c39ee.md): directory, node types, data node dimension và mapping theo loại nút.
4. [Create a Dimension to Categorize Data](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Modeling-Data-in-the-Data-Builder/create-a-dimension-to-categorize-data-5aae0e9.md): dimension cho phân loại số đo và tổ chức.
5. [Enable Time-Dependency for a Dimension or Text Entity](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Modeling-Data-in-the-Data-Builder/enable-time-dependency-for-a-dimension-or-text-entity-11b2ff4.md): hiệu lực ngày, inclusive boundary, overlap và reference date variable.
6. [Preview Data in an Analytic Model](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Modeling-Data-in-the-Data-Builder/preview-data-in-an-analytic-model-9f1fa73.md): filter/variable, drill và hiển thị tổng/zero suppression; export theo bảo vệ model.
7. [Securing Data with Data Access Controls](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Integrating-data-and-managing-spaces/Data-Access-Control/securing-data-with-data-access-controls-a032e51.md): quyền dữ liệu phải được xem riêng với cấu trúc trình bày và đường tiêu thụ.
