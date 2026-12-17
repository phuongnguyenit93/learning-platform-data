# Thử đọc một phạm vi nhỏ và lưu số kiểm soát

> **Trọng tâm bài học:** thử một lát dữ liệu SAP đủ nhỏ để kiểm soát ảnh hưởng nhưng đủ khó để phát hiện sai khóa, sai dấu, sai bộ lọc và sai phạm vi quyền. **Nguyên tắc cốt lõi:** một lần đọc thành công chỉ trở thành bằng chứng khi giữ được hợp đồng đọc, tập khóa, số kiểm soát và phiên dữ liệu có thể đối chiếu; vài dòng preview đẹp hoặc một tổng tiền khớp chưa chứng minh đã nhận đủ dữ liệu.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Chọn phạm vi thử hữu hạn theo nhu cầu báo cáo, không nhầm giới hạn hiển thị với giới hạn đọc ở nguồn.
2. Lập hợp đồng về đối tượng, trường, khóa, bộ lọc, danh tính và thời điểm dữ liệu trước khi chạy thử.
3. Tính số kiểm soát theo đơn vị tiền, dấu, nhóm và tập khóa từ một bộ chứng từ tự chứa.
4. Đối chiếu nguồn, kết quả thu nhận và đích; phát hiện cả trường hợp cùng tổng, cùng số dòng nhưng vẫn sai dữ liệu.
5. Lưu hồ sơ có thể chạy lại, phân biệt kết luận về fixture với bằng chứng runtime SAP và giới hạn suy rộng.

## 1. Phép đọc nhỏ phải trả lời được một câu hỏi lớn hơn “kết nối được chưa?”

Một nhóm đã chọn được ứng viên nguồn cho báo cáo doanh thu. Connection được tạo, đối tượng hiện trong danh mục, preview trả ra vài dòng. Đây là lúc dễ kết luận quá sớm: “Nguồn đọc được, có thể giao nhóm phát triển xây luồng.”

Phép thử nhỏ cần trả lời những câu cụ thể hơn:

- Đang đọc đúng đối tượng và đúng hạt dữ liệu đã chọn, hay một view tổng hợp có tên tương tự?
- Danh tính kết nối nhìn thấy đúng công ty, ledger, loại chứng từ và các trường cần thiết chưa?
- Bộ lọc được áp dụng ở đâu; có thực sự hạn chế công việc tại nguồn không?
- Số tiền đi cùng mã tiền nào, dấu có bị đổi, số 0 có bị bỏ và khóa có bị cắt mất số 0 đầu không?
- Đã nhận trọn phạm vi thử hay mới nhận một trang, một phần preview hoặc một batch?
- Hai bên đang được so ở cùng phiên dữ liệu, hay nguồn đã thay đổi giữa hai lần đọc?
- Kết quả lưu lại có đủ để một người khác kiểm tra kết luận mà không xin quyền rộng hơn không?

Phạm vi nhỏ là công cụ làm rõ hợp đồng và lỗi ngữ nghĩa, không phải một phép đo năng lực toàn hệ thống. Đọc đúng chín dòng không chứng nhận thời gian tải chín triệu dòng, hoạt động delta nhiều ngày, khôi phục sau gián đoạn hoặc mọi kiểu dữ liệu của đối tượng.

### 1.1. Tách ba loại kết luận

| Kết luận | Bằng chứng tối thiểu | Điều chưa được suy ra |
|---|---|---|
| Có khả năng kết nối và nhận phản hồi | Đúng hệ thống, đối tượng, danh tính, request và phản hồi | Chưa chứng minh đủ dòng hoặc đúng số |
| Lát thử đạt đối chiếu | Cùng contract/phiên, đủ khóa, trường, tiền và quyền; không lỗi chưa xử lý | Chưa chứng minh hiệu năng hay delta dài hạn |
| Đủ cơ sở mở bước thử tiếp | Các điều kiện hỗ trợ tuyến được xác minh, rủi ro còn lại có chủ xử lý | Chưa phải quyết định production hoặc công bố báo cáo chính thức |

Nếu tuyến nguồn–consumer không nằm trong phạm vi được hỗ trợ thì preview thành công không sửa được vấn đề đó. Phải quay lại cổng lựa chọn tuyến, không biến thử nghiệm thành cách vượt hạn chế truy cập.

### 1.2. Các lưu ý sản phẩm SAP liên quan

Trong SAP Datasphere, xem dữ liệu, federation, remote table replication và replication flow là các đường thao tác khác nhau. Khả năng của một connection ở đường này không tự động áp dụng cho đường kia. Cần đối chiếu connection nguồn, connection đích, loại space và load type tương ứng trong tài liệu [Select Source and Target Connections for Replication Flows](https://help.sap.com/docs/SAP_DATASPHERE/c8a54ee704e94e15926551293243fd1d/10891192186c4920b08939a7b46adc79.html).

Tài liệu [Viewing Object Data](https://help.sap.com/docs/SAP_DATASPHERE/c8a54ee704e94e15926551293243fd1d/b338e4aa7e7e494eb68c383720ebfd3a.html) phân biệt các vị trí xem dữ liệu; data flow editor có preview giới hạn. Không đặt một số dòng mặc định chung cho mọi màn hình, adapter hoặc release. Riêng mục **Preview Data in Data Flows** của tài liệu được dẫn mô tả preview tối đa 1.000 bản ghi đầu được truy xuất, và filter preview chỉ áp trên tập 1.000 bản ghi ấy. Không coi filter đó là selection đầy đủ của nguồn hay chuyển giới hạn này sang mọi Data Viewer. “Hiện 100 dòng” cũng không có nghĩa nguồn chỉ có 100 dòng hoặc hệ thống chỉ xử lý 100 dòng để tạo kết quả.

## 2. Thiết kế lát thử trước khi nhấn đọc

### 2.1. Nhỏ theo tài nguyên, có chủ đích theo nghiệp vụ

Một lát thử tốt không chỉ là “lấy một ngày bất kỳ”. Nó nên chứa các trường hợp có khả năng phân biệt lỗi:

- Ít nhất hai dòng cùng chứng từ nếu nguồn ở hạt dòng.
- Một dòng âm hợp lệ; nếu có ý nghĩa nghiệp vụ, một cặp điều chỉnh triệt tiêu.
- Một dòng giá trị 0 để kiểm tra không bị bỏ vì điều kiện sai.
- Các dòng tại hoặc gần biên ngày được chọn.
- Khóa có thể trùng phần số chứng từ giữa công ty hoặc hệ thống.
- Nhiều mã tiền nếu phạm vi báo cáo thật có nhiều mã tiền; không gộp thành một tổng vô nghĩa.
- Một tình huống thử quyền có kết quả được phép và một tình huống bị từ chối trong môi trường được phê duyệt.

Không cần ép mọi trường hợp vào lần đọc đầu. Có thể chia thành một lát chuẩn và các ca ngoại lệ độc lập; mỗi ca cần contract và số kỳ vọng riêng. Không cộng các delta của những ca độc lập rồi gọi là sai lệch chung.

Độ nhỏ cần được thống nhất với người quản trị nguồn. Ví dụ, một công ty, một ledger, hai ngày, các trường cần thiết và một giới hạn thời gian đã duyệt là một đề xuất thử, không phải giá trị SAP mặc định. Với nguồn rất lớn, phép `COUNT(*)` hoặc tổng hợp cả phạm vi vẫn có thể tốn tài nguyên dù kết quả chỉ là một dòng.

### 2.2. Không nhầm bốn tầng giới hạn

| Tầng | Câu hỏi phải xác minh | Bằng chứng phù hợp |
|---|---|---|
| Bộ lọc nghiệp vụ | Dòng nào thuộc báo cáo thử? | Predicate, tham số, vai trò ngày và phạm vi quyền |
| Bộ lọc/selection của tuyến | Consumer truyền được điều kiện nào tới nguồn? | Tài liệu và cấu hình của đúng nguồn/connection |
| Giới hạn thực thi | Request có timeout, phân trang, quota hoặc giới hạn batch nào? | Run/request details; quy tắc hoàn tất của tuyến |
| Giới hạn hiển thị | Màn hình đang hiển thị bao nhiêu dòng trong kết quả? | Thông báo preview, số dòng tải/hiển thị, trạng thái tiếp trang |

Ví dụ, một báo cáo đích chỉ lọc công ty sau khi đã sao chép toàn bộ dữ liệu không chứng minh đã giảm tải nguồn. Ngược lại, một selection được hỗ trợ ở nguồn có thể thực sự thu hẹp tập đọc nhưng vẫn phải kiểm tra biên và hành vi null.

Với remote table, [Restrict Remote Table Data Loads](https://help.sap.com/docs/SAP_DATASPHERE/be5967d099974c69b77f4549425ca4c0/bd1ece5c9f78444c87708ef11eed0a31.html) mô tả các cách hạn chế cột và dữ liệu cùng những điều kiện riêng. Không chuyển nguyên quy tắc của remote table sang replication flow. Với mỗi tuyến, xác minh selection/projection được hỗ trợ trước khi coi phạm vi thử đã được giới hạn đúng chỗ.

### 2.3. Phiếu hợp đồng đọc tối thiểu

Một phiếu phải đủ rõ để hai người độc lập chọn ra cùng tập dòng từ cùng phiên nguồn:

```text
ReadContract: SMALL-READ-V1
Purpose: Kiểm chứng đọc dòng chứng từ, chưa đo tải production
Environment: QA; định danh hệ thống/tenant và release có bằng chứng
SourceObject: định danh kỹ thuật của đối tượng đã qua cổng hỗ trợ
Route: connection + interface + consumer + load type đã kiểm chứng
Grain: một dòng nghiệp vụ theo khóa đầy đủ của nguồn
Identity: tài khoản kỹ thuật và vai trò người đối chiếu, không lưu bí mật
Projection: khóa + bộ lọc + amount/currency + trường truy vết bắt buộc
Selection: giá trị và toán tử cụ thể, không ghi chung “hai ngày gần nhất”
SourceVersion: snapshot/bản trích xuất ổn định hoặc phương án căn chỉnh khác
TargetVersion: run/phiên đích đã đóng, không đọc lẫn nhiều lần chạy
Completion: điều kiện hết phạm vi, hết trang/batch và không lỗi bỏ sót
Controls: số dòng vật lý, khóa, null, tổng theo tiền/dấu/nhóm, tập chênh
StopCondition: dừng và báo người phụ trách khi vượt giới hạn thử được duyệt
EvidenceAudience: ai được xem dữ liệu dòng, ai chỉ được xem kết luận
```

Các tên trên là mẫu thiết kế của bài, không phải một định dạng manifest chuẩn của SAP. Khi triển khai thật, gắn chúng với đối tượng, tham số và log mà tuyến thực tế cung cấp.

### 2.4. Khóa thời gian trước khi so tiền

“Chạy cả hai bên lúc 15 giờ” không bảo đảm cùng dữ liệu. Một lần đọc nguồn có thể kéo dài qua nhiều thời điểm; một lần thu nhận có thể nhận một số thay đổi trước khi phần còn lại tới.

Ưu tiên một căn cứ đối chiếu phù hợp được hệ thống hỗ trợ và được chủ nguồn chấp thuận:

1. Bản snapshot hoặc bản xuất bất biến có định danh rõ ràng, đủ phạm vi thử.
2. Một tập dữ liệu kiểm thử ổn định được quản lý; không yêu cầu dừng hệ thống production để làm bài.
3. Một phương án căn chỉnh nguồn–đích có lịch sử thay đổi đủ chứng minh cả hai đã tới cùng trạng thái.

Ghi rõ phương án nào đã dùng. Nếu chỉ đọc live hai lần mà chưa biết nguồn thay đổi gì giữa hai lần đó, kết luận là **chưa so sánh được cùng phiên**, không phải tự chọn tổng thuận lợi hơn. `MAX(ChangedAt)` giống nhau cũng không chứng minh mọi dòng đã đầy đủ.

```mermaid
flowchart TD
    A["Chốt câu hỏi và phạm vi thử"] --> B["Xác minh nguồn - tuyến - quyền"]
    B --> C["Đóng hợp đồng và phiên nguồn"]
    C --> D["Tính số kiểm soát nguồn"]
    D --> E["Đọc trọn phạm vi qua tuyến dự kiến"]
    E --> F["Đóng phiên đích và giữ run details"]
    F --> G["So khóa - trường - tổng theo tiền"]
    G --> H{"Đủ và đúng trong cùng ngữ cảnh?"}
    H -->|"Có"| I["Lưu hồ sơ và giới hạn kết luận"]
    H -->|"Không"| J["Phân loại sai lệch - giữ bằng chứng"]
    J --> K["Sửa đúng tầng rồi chạy ca mới"]
    K --> C
```

## 3. Ví dụ hoàn chỉnh: lát đọc hai ngày và hai công ty

### 3.1. Bối cảnh và định nghĩa chỉ tiêu

Nhóm cần thử thu nhận dòng chứng từ từ một hệ thống SAP S/4HANA QA sang vùng đích thử nghiệm của SAP Datasphere. Hồ sơ môi trường dự kiến là on-premise 2023 và đường CDS extraction tới replication flow với tải ban đầu; nhóm vẫn phải kiểm tra release/stack, CDS cụ thể, connection, target và mode theo tài liệu của hệ thống thực. Tên logic `EDU_DOC_ITEM` dưới đây là **nguồn giả lập phục vụ học tập**, không phải CDS được SAP phát hành hoặc cam kết rằng tên này có sẵn.

Bài chỉ kiểm chứng một trạng thái nguồn `SRC_S0` đã đóng băng, không khẳng định replication flow tự tạo snapshot nhất quán giữa nhiều đối tượng. Không có lệnh tạo/sửa/xóa bút toán thật, thay quyền sản xuất hoặc chạy kết nối SAP trong bài.

Chỉ tiêu thử là **giá trị phát sinh có dấu theo tiền công ty của các dòng POSTED trong hai ngày ghi sổ**. Đây không phải số dư công nợ hoặc doanh thu đã được kế toán xác nhận. Tên trường là tên logic; trước khi triển khai phải mapping sang trường nguồn đúng nghĩa, quy tắc dấu và currency reference phù hợp.

```text
ContractId: SMALL-READ-V1
SourceSystem: ERP_QA
Ledger: 0L
CompanyCode: 1000 hoặc 2000
FiscalYear: 2027
PostingDate: >= 2027-01-31 và < 2027-02-02
BusinessStatus: POSTED
AmountRole: SignedCompanyAmount
CurrencyRole: CompanyCurrency
SourceVersion: SRC_S0, bất biến; đóng tại 2027-02-02T08:00:00Z
TargetVersion: TGT_RUN_01, chỉ chứa lần đọc SRC_S0 của phạm vi này
ReferenceIdentity: U_ALL, được phép đọc cả 1000 và 2000 trong fixture
AdditionalIdentity: U_1000, chỉ được phép đọc 1000
NullPolicy: khóa, amount, currency hoặc trường selection bắt buộc bị thiếu => lỗi
AmountRepresentation: số thập phân có dấu; không lấy chuỗi đã format để cộng
```

Khóa của fixture gồm:

```text
(SourceSystem, Ledger, CompanyCode,
 FiscalYear, DocumentNumber, ItemKey)
```

Không coi bộ khóa này là khóa mặc định cho mọi CDS kế toán. Một nguồn khác có thể dùng cấp hạt khác, chẳng hạn một loại line item cụ thể; phải xác định từ metadata và dữ liệu thật. Trong fixture, `ItemKey` giữ kiểu chuỗi, các số 0 đầu không bị bỏ.

### 3.2. Toàn bộ dữ kiện nguồn

Tất cả dòng có `FiscalYear=2027`. Các mã chứng từ trong bảng là chuỗi. `ID` chỉ giúp nói chuyện trong bài, không thay thế khóa.

| ID | SourceSystem | Ledger | CompanyCode | DocumentNumber | ItemKey | PostingDate | BusinessStatus | SignedCompanyAmount | CompanyCurrency |
|---|---|---|---|---|---|---|---|---:|---|
| R01 | ERP_QA | 0L | 1000 | 00900001 | 001 | 2027-01-31 | POSTED | 120.00 | EUR |
| R02 | ERP_QA | 0L | 1000 | 00900001 | 002 | 2027-01-31 | POSTED | 80.00 | EUR |
| R03 | ERP_QA | 0L | 1000 | 00900002 | 001 | 2027-01-31 | POSTED | -30.00 | EUR |
| R04 | ERP_QA | 0L | 1000 | 00900003 | 001 | 2027-02-01 | POSTED | 50.00 | EUR |
| R05 | ERP_QA | 0L | 1000 | 00900004 | 001 | 2027-02-01 | POSTED | 25.00 | EUR |
| R06 | ERP_QA | 0L | 1000 | 00900005 | 001 | 2027-02-01 | POSTED | -25.00 | EUR |
| R07 | ERP_QA | 0L | 2000 | 00900001 | 001 | 2027-01-31 | POSTED | 200.00 | USD |
| R08 | ERP_QA | 0L | 2000 | 00900006 | 001 | 2027-02-01 | POSTED | -40.00 | USD |
| R09 | ERP_QA | 0L | 2000 | 00900007 | 001 | 2027-02-01 | POSTED | 0.00 | USD |
| R10 | ERP_QA | 0L | 1000 | 00900008 | 001 | 2027-01-30 | POSTED | 70.00 | EUR |
| R11 | ERP_QA | 0L | 1000 | 00900009 | 001 | 2027-02-02 | POSTED | 90.00 | EUR |
| R12 | ERP_QA | 0L | 1000 | 00900010 | 001 | 2027-02-01 | DRAFT | 60.00 | EUR |
| R13 | ERP_QA | 2L | 1000 | 00900011 | 001 | 2027-02-01 | POSTED | 100.00 | EUR |
| R14 | ERP_B | 0L | 1000 | 00900012 | 001 | 2027-02-01 | POSTED | 110.00 | EUR |

R05 và R06 là hai dòng nghiệp vụ hợp lệ có dấu ngược nhau; tổng cặp bằng 0 nhưng không được loại. R09 cũng phải tồn tại. R01 và R07 cố ý có cùng năm, số chứng từ và số dòng nhưng khác công ty; nếu dùng khóa thiếu công ty sẽ xung đột.

Theo U_ALL, tập đúng là **R01–R09**. R10 nằm trước biên đầu; R11 đúng biên cuối loại trừ; R12 sai trạng thái; R13 sai ledger; R14 sai hệ thống. Bộ lọc thời gian dùng trường ngày, không chuyển trường này thành timestamp UTC rồi tự đổi ngày.

### 3.3. Tính số kiểm soát độc lập trước khi đọc đích

| Công ty / tiền | Tập ID | Dòng vật lý | Khóa phân biệt | Tổng dương | Tổng âm | Dòng 0 | Tổng có dấu |
|---|---|---:|---:|---:|---:|---:|---:|
| 1000 / EUR | R01–R06 | 6 | 6 | 275.00 | -55.00 | 0 | 220.00 |
| 2000 / USD | R07–R09 | 3 | 3 | 200.00 | -40.00 | 1 | 160.00 |

Có chín dòng/chín khóa toàn phạm vi. Có năm dòng dương, ba dòng âm và một dòng 0. Các trường bắt buộc không có null. Không có một “tổng tiền 380” hợp lệ để công bố, vì EUR và USD không cùng đơn vị. Bài không thực hiện quy đổi tiền.

Phân nhóm theo ngày giúp phát hiện bộ lọc hoặc ngày mapping sai:

| PostingDate | Công ty / tiền | Số dòng | Dương | Âm | Tổng có dấu |
|---|---|---:|---:|---:|---:|
| 2027-01-31 | 1000 / EUR | 3 | 200.00 | -30.00 | 170.00 |
| 2027-01-31 | 2000 / USD | 1 | 200.00 | 0.00 | 200.00 |
| 2027-02-01 | 1000 / EUR | 3 | 75.00 | -25.00 | 50.00 |
| 2027-02-01 | 2000 / USD | 2 | 0.00 | -40.00 | -40.00 |

Đừng hiểu 0.00 ở cột tổng dương của nhóm USD ngày 01/02 là không có dòng trong nhóm: nhóm có R08 và R09. Cần count theo dấu và count tổng để diễn giải đúng.

Kỳ vọng theo U_1000 là sáu dòng R01–R06 và 220.00 EUR; không có dòng hoặc tổng USD của công ty 2000. Các số của U_ALL không phải chuẩn để buộc U_1000 nhìn thấy rộng hơn.

### 3.4. Thực hiện phép đọc có kiểm soát

Trình tự dưới đây là quy trình kiểm chứng, không phải một chuỗi nút cố định cho mọi release:

1. **Xác nhận quyền và giới hạn thử.** Người phụ trách nguồn đồng ý phạm vi, trường, tuyến, ngân sách thời gian/tài nguyên và cách ngừng thử. Không đưa mật khẩu hoặc token vào phiếu.
2. **Đóng SRC_S0.** Xác nhận snapshot/fixture có đủ R01–R14 và trạng thái ổn định; tính kỳ vọng R01–R09 theo contract. Không lấy dữ liệu preview đích để tự tạo “chuẩn nguồn”.
3. **Kiểm tra projection.** Giữ đủ khóa, trường selection, amount/currency và thông tin truy vết cần thiết. Tối giản các thuộc tính khác, đặc biệt dữ liệu cá nhân không phục vụ phép thử.
4. **Cấu hình đúng đường đọc.** Ghi selection ở tầng thực sự hỗ trợ nó. Nếu tuyến không hỗ trợ một điều kiện, báo hạn chế và thiết kế phương án được chấp thuận; không tuyên bố đã push down chỉ vì UI có ô filter.
5. **Chạy một lần và chờ điều kiện hoàn tất.** Thu run/request ID, thời điểm bắt đầu/kết thúc, mode, object, số batch/trang nếu có, trạng thái lỗi và các count đúng nghĩa. Không mở hai lần chạy trùng khi lần trước chưa rõ kết quả.
6. **Đóng TGT_RUN_01.** Đọc đối tượng đích phù hợp với kết quả cần kiểm chứng: hiện trạng hay log sự kiện. Bài dùng bảng hiện trạng riêng cho một lát initial, không cộng log sự kiện với hiện trạng.
7. **Đối chiếu theo thứ tự.** Cùng contract/phiên → schema/null → count vật lý/khóa → thiếu/thừa khóa → field theo khóa → tổng nhóm/dấu → quyền → hồ sơ.
8. **Kết luận có giới hạn.** Chín khóa đúng chưa chứng minh luồng delta. Giao việc tiếp theo phải chỉ ra những loại thay đổi và khối lượng chưa thử.

Trong SAP Datasphere, [Monitoring Flows](https://help.sap.com/docs/SAP_DATASPHERE/be5967d099974c69b77f4549425ca4c0/b661ea0766a24c7d839df950330a89fd.html) cung cấp trạng thái và chi tiết lần chạy; những count hiển thị cần được đọc theo đúng loại flow và màn hình. `Active` của một replication flow Initial and Delta không mang nghĩa một job hữu hạn đã kết thúc. Theo thiết lập mặc định **On Delta Interval**, flow tiếp tục kiểm tra thay đổi; tài liệu run settings còn mô tả **At Scheduled Time**, xử lý phần delta sẵn có rồi kết thúc lượt chạy. Vì vậy phải ghi load type và run setting thực tế, không suy điều kiện hoàn tất chỉ từ tên mode. Một log chạy thành công là bằng chứng kỹ thuật cần lưu, không thay thế đối chiếu nghiệp vụ của lát thử.

### 3.5. Bốn quyết định thiết kế và lý do

**Một: chọn hai ngày với biên trên loại trừ.** R10/R11 giúp phát hiện lấy thiếu hoặc thừa ngày. Viết `>= 31/01` và `< 02/02` rõ hơn “cuối tháng và đầu tháng”; vẫn phải dùng kiểu ngày và toán tử mà tuyến hỗ trợ.

**Hai: giữ nhiều mức kiểm soát.** R05/R06 mất cùng lúc không đổi net EUR; R09 mất không đổi net USD. Vì vậy, tổng có dấu phải đi cùng tổng dương/âm, count và tập khóa. Nếu chỉ lưu một ảnh tổng, hai lỗi này có thể qua nghiệm thu.

**Ba: đối chiếu amount theo khóa sau kiểm tra uniqueness.** R01 giảm 10 và R02 tăng 10 giữ nguyên count, tập khóa và mọi tổng nhóm đã nêu. Chỉ so số từng khóa mới bắt được lỗi; dùng `DISTINCT` để “sửa trùng” có thể tiếp tục che vấn đề.

**Bốn: tách phiên và tách danh tính.** Chênh 15 EUR do R04 thay đổi tại nguồn không tự động là lỗi thu nhận; phải căn chỉnh phiên. Tương tự, U_1000 ít dòng hơn U_ALL là đúng nếu quyền đúng. Không sửa filter hay cấp thêm quyền để ép mọi lần đọc có cùng số.

### 3.6. Hồ sơ nghiệm thu đầu-cuối đã điền cho fixture

Gói `SMALL-READ-S0-01` gồm contract, định nghĩa khóa/mapping, bảng nguồn, tập chuẩn, kết quả kiểm soát và quyết định. Các quan sát sau **giả lập để minh họa cách điền**, không phải tuyên bố đã chạy runtime SAP.

| Cổng | Given — điều kiện | When — thao tác | Then — kỳ vọng và quan sát mô phỏng |
|---|---|---|---|
| G1 — đủ điều kiện thử | Đúng hệ thống/tuyến/quyền trong hồ sơ đã được xác minh | Người phụ trách duyệt phạm vi | Chỉ thử phạm vi đã duyệt; phần hỗ trợ thực phải có bằng chứng, không dùng fixture thay thế |
| G2 — chọn nguồn | SRC_S0 bất biến và SMALL-READ-V1 | Áp đầy đủ selection cho U_ALL | R01–R09; chín khóa; R10–R14 không thuộc kết quả: PASS phần lựa chọn fixture |
| G3 — thu nhận | TGT_RUN_01 đóng và không báo phần còn chờ | Đếm, kiểm null, khóa và giá trị | Chín dòng/chín khóa; không null bắt buộc; mọi field bắt buộc bằng nguồn: PASS fixture |
| G4 — đối chiếu tiền | Cùng hai phiên và không có khóa chênh | Gom theo công ty/tiền/ngày/dấu | 220 EUR và 160 USD, các subtotal ở mục 3.3 khớp: PASS fixture |
| G5 — thử quyền | U_1000 chỉ được đọc 1000 | Đọc và export bằng đường được thiết kế | Oracle fixture: chỉ R01–R06/220 EUR, không có USD hoặc khóa 2000. Runtime SAP: NOT_TESTED trong bài; chỉ PASS khi quan sát và bằng chứng của cả hai đường đều đúng |
| G6 — nhánh lỗi | Ca độc lập bỏ R05/R06 tại đích | Lặp kiểm soát đầy đủ | EUR vẫn 220 nhưng thiếu hai khóa, dương/âm sai: FAIL đối chiếu; không công bố như đủ |
| G6-R — thử lại | Sửa đúng tầng làm mất dòng, giữ quan sát cũ | Thu nhận SRC_S0 thành phiên đích mới TGT_RETEST_02 | Khôi phục R05/R06, đủ chín khóa, dương/âm đúng: PASS đúng nhánh đã sửa; không ghi đè bằng chứng TGT_RUN_01 |
| G6-F — lỗi bù amount | Ca riêng đủ chín khóa nhưng R01=110, R02=90 EUR | So field từng khóa sau cổng uniqueness | Các tổng vẫn khớp, nhưng R01 lệch -10 và R02 lệch +10 EUR: FAIL cổng field; không ký bằng net delta 0 |
| G6-FR — thử lại field | Sửa mapping gây sai ở G6-F, không sửa SRC_S0 | Thu nhận và kiểm phiên TGT_RETEST_03 theo SMALL-READ-V1 | R01=120, R02=80; không còn khác field, đủ chín khóa và các tổng chuẩn: PASS đúng nhánh fixture đã sửa |
| G7 — bàn giao | Các cổng thuộc phạm vi đã có bằng chứng | Ghi kết luận và phần chưa thử | Chấp nhận lát thử fixture; chưa ký production, hiệu năng hay delta |

**Ngoại lệ dữ liệu cụ thể:** ở một ca riêng, R04 tới đích với amount null. Count vật lý vẫn chín, nhưng số amount hợp lệ còn tám và phần EUR cộng được chỉ 170.00. Không đổi null thành 0 rồi ký tổng 170.00. Giữ khóa R04 trong hồ sơ được phép xem, chặn chứng nhận đủ, tìm lỗi mapping/kiểu dữ liệu/nguồn và chạy một phiên sửa mới.

Nếu G1 chưa được chứng minh, không dùng G2–G4 của fixture để mở kết nối thật. Nếu G5 không thể chạy vì lỗi dịch vụ, ghi BLOCKED, không xem việc không trả dữ liệu là ca từ chối quyền đã PASS.

**Phiếu kết luận mẫu:** SMALL-READ-S0-01 đạt đối chiếu fixture cho SMALL-READ-V1 với chín khóa, 220 EUR/160 USD, không null bắt buộc và không khác field; quan sát lỗi cùng hai retest được giữ riêng. Người phụ trách nguồn xác nhận giới hạn và căn cứ G1, người kiểm thử xác nhận số liệu cùng bằng chứng G2–G6, người nhận xác nhận giới hạn tại G7. Đây là phân công của hồ sơ học tập, không phải role SAP mặc định. Chưa có bằng chứng runtime G1/G5 thì phần ấy vẫn NOT_TESTED, chưa ký production hoặc mở rộng khối lượng. Việc tiếp theo là kiểm chứng chính tuyến đã chọn trong QA theo phạm vi được duyệt, không tự mở thêm quyền hay chuyển sang tải toàn bộ.

## 4. Tạo và đọc số kiểm soát đúng nghĩa

### 4.1. Bộ kiểm soát theo tầng

**Ở nguồn**, giữ kết quả selection theo đúng đối tượng/ngữ nghĩa/quyền. Đếm trên bảng cơ sở rộng hơn không tự động là chuẩn cho một CDS có filter, join, logic quyền hoặc cấp hạt khác.

**Ở tầng thu nhận**, lưu count theo nghĩa kỹ thuật của tuyến: có thể là bản ghi truyền, batch, operation hoặc object. Một update có thể tạo nhiều bản ghi kỹ thuật tùy nguồn và cơ chế; không buộc count sự kiện phải bằng số dòng hiện trạng.

**Ở đích**, kiểm tra trạng thái cuối mà báo cáo sẽ dùng, gồm uniqueness, lỗi bị cách ly, dữ liệu chưa merge/đang chờ nếu cơ chế có, và các trường cần truy vết. Không đọc đích giữa chừng rồi gán nhãn phiên hoàn chỉnh.

Một bộ kiểm soát nên có:

- Số dòng vật lý và số khóa nghiệp vụ phân biệt.
- Số khóa null, khóa trùng, trường bắt buộc null và mã tiền không hợp lệ theo contract.
- Tập khóa thiếu/thừa và số tiền/trường selection khác theo khóa.
- Số dòng dương/âm/0; tổng dương, tổng âm, net theo tiền và nhóm liên quan.
- Phân bố theo ngày/công ty/ledger hoặc chiều phân biệt lỗi của lát thử.
- Định danh phiên nguồn/đích, kết quả hoàn tất và các dòng lỗi/chưa xử lý.

Không phải lúc nào cũng cần lưu mọi dòng thô lâu dài. Nhưng với lát nhỏ này, cần có bằng chứng đủ chi tiết để chứng minh tập khóa và amount; nếu chính sách không cho lưu dòng thì phải thiết kế cách tái kiểm tra được phép, không chỉ bỏ kiểm soát.

### 4.2. SQL minh họa trên hai bản đối chiếu đã được phép

Đoạn SQL sau minh họa tư duy trong SAP HANA SQL, không phải câu lệnh gọi CDS extraction hoặc tự cấp quyền nguồn. Giả sử `CHECK_SOURCE_S0` và `CHECK_TARGET_S0` là hai quan hệ đối chiếu đã được tạo/lưu hợp lệ, chỉ chứa phạm vi của SMALL-READ-V1 và cùng phiên S0. Việc tạo chúng nằm ngoài bài. Tên cột là tên logic, cần thay đúng mapping khi dùng thật.

Kiểm soát cơ bản theo công ty và mã tiền:

```sql
SELECT
    "CompanyCode",
    "CompanyCurrency",
    COUNT(*) AS "PhysicalRows",
    SUM(CASE WHEN "SignedCompanyAmount" IS NULL THEN 1 ELSE 0 END)
        AS "NullAmounts",
    SUM(CASE WHEN "SignedCompanyAmount" > 0 THEN 1 ELSE 0 END)
        AS "PositiveRows",
    SUM(CASE WHEN "SignedCompanyAmount" < 0 THEN 1 ELSE 0 END)
        AS "NegativeRows",
    SUM(CASE WHEN "SignedCompanyAmount" = 0 THEN 1 ELSE 0 END)
        AS "ZeroRows",
    SUM(CASE WHEN "SignedCompanyAmount" > 0
             THEN "SignedCompanyAmount" ELSE 0 END) AS "PositiveAmount",
    SUM(CASE WHEN "SignedCompanyAmount" < 0
             THEN "SignedCompanyAmount" ELSE 0 END) AS "NegativeAmount",
    SUM("SignedCompanyAmount") AS "NetAmount"
FROM "CHECK_TARGET_S0"
GROUP BY "CompanyCode", "CompanyCurrency";
```

Chạy logic tương ứng cho nguồn chuẩn rồi so từng nhóm. Kết quả `SUM` không thay thế `NullAmounts`: phép cộng có thể bỏ qua giá trị null, tạo một subtotal trông hợp lý nhưng thiếu cơ sở. Khi tập hoàn toàn rỗng, phải diễn giải cùng count và hợp đồng, không tự đổi thành KPI 0 hợp lệ.

Kiểm tra trùng bằng đầy đủ khóa, không nối chuỗi các thành phần rồi hy vọng không va chạm:

```sql
SELECT
    "SourceSystem", "Ledger", "CompanyCode",
    "FiscalYear", "DocumentNumber", "ItemKey",
    COUNT(*) AS "Copies"
FROM "CHECK_TARGET_S0"
GROUP BY
    "SourceSystem", "Ledger", "CompanyCode",
    "FiscalYear", "DocumentNumber", "ItemKey"
HAVING COUNT(*) <> 1;
```

Kết quả đúng của lát initial là không có dòng trùng; đồng thời phải kiểm null riêng. Một khóa chưa xuất hiện không bị query này tìm thấy, nên vẫn phải đối chiếu tập khóa với chuẩn.

Dùng phép hiệu hai tập để tìm khóa thiếu:

```sql
SELECT
    "SourceSystem", "Ledger", "CompanyCode",
    "FiscalYear", "DocumentNumber", "ItemKey"
FROM "CHECK_SOURCE_S0"
EXCEPT
SELECT
    "SourceSystem", "Ledger", "CompanyCode",
    "FiscalYear", "DocumentNumber", "ItemKey"
FROM "CHECK_TARGET_S0";
```

Đảo thứ tự hai quan hệ để tìm khóa thừa. `EXCEPT` là phép so tập; nó không thay kiểm multiplicity. Đích có hai bản sao cùng khóa vẫn có thể cho tập hiệu rỗng, nên không được bỏ query kiểm trùng.

Sau khi đảm bảo khóa đủ/không null/không trùng, kiểm giá trị theo khóa:

```sql
SELECT
    s."SourceSystem", s."Ledger", s."CompanyCode",
    s."FiscalYear", s."DocumentNumber", s."ItemKey",
    s."SignedCompanyAmount" AS "SourceAmount",
    t."SignedCompanyAmount" AS "TargetAmount"
FROM "CHECK_SOURCE_S0" s
JOIN "CHECK_TARGET_S0" t
  ON s."SourceSystem" = t."SourceSystem"
 AND s."Ledger" = t."Ledger"
 AND s."CompanyCode" = t."CompanyCode"
 AND s."FiscalYear" = t."FiscalYear"
 AND s."DocumentNumber" = t."DocumentNumber"
 AND s."ItemKey" = t."ItemKey"
WHERE s."SignedCompanyAmount" <> t."SignedCompanyAmount"
   OR s."CompanyCurrency" <> t."CompanyCurrency"
   OR s."PostingDate" <> t."PostingDate"
   OR s."BusinessStatus" <> t."BusinessStatus";
```

Điều kiện so trên giả định các field bắt buộc đã qua cổng không-null. Nếu thiết kế cho phép null ở một thuộc tính tùy chọn, phải định nghĩa phép so null-safe tương ứng; không dùng `<>` rồi kết luận không có khác biệt khi một vế null. Độ chính xác amount phải được thống nhất theo nguồn; không chuyển sang số thực nhị phân hoặc áp dung sai tùy ý để làm khớp.

Tài liệu [SAP HANA Cloud SQL — SELECT](https://help.sap.com/docs/HANA_CLOUD_DATABASE/c1d3f60099654ecfb3fe36ac93c121bb/20fcf24075191014a89e9dc7b8408b26.html) là điểm đối chiếu cú pháp. Không suy rằng mọi editor Datasphere, nguồn remote hoặc analytical query đều nhận nguyên đoạn SQL này hoặc giữ nguyên ngữ nghĩa analytical engine.

### 4.3. Hash giúp nhận diện bằng chứng, không tự chứng minh độ đầy đủ

Một checksum của file đầu ra có ích để xác định file có bị thay đổi sau khi ký hay không. Nó không chứng minh file đã chứa đủ nguồn. Hai bên cùng export thiếu R05/R06 vẫn có thể khớp nhau nếu đều dùng sai chuẩn.

Nếu dùng hash theo nội dung để so bản trích xuất, phải quy định trước:

- Thứ tự cột, thứ tự sắp xếp đầy đủ theo khóa và biểu diễn mã/kiểu dữ liệu.
- Cách giữ số 0 đầu, scale amount, dấu, mã tiền, null khác chuỗi rỗng.
- Encoding, xuống dòng, ký tự phân cách và escaping; text có dấu không bị biến đổi tùy công cụ.
- Tập field đưa vào hash và phạm vi quyền của người có thể đọc bằng chứng.

Hash khác có thể do format khác chứ không phải nghiệp vụ khác. Hash bằng không thay được số dòng, tập khóa và chuẩn nguồn độc lập. Không tự băm một ảnh chụp màn hình rồi gọi đó là checksum của dữ liệu nguồn.

## 5. Các ca độc lập làm lộ giới hạn của một tổng đúng

Tất cả ca sau khởi đầu lại từ SRC_S0 và kết quả chuẩn R01–R09. Chỉ thay điều được nêu trong từng ca; không cộng delta giữa các dòng của bảng.

| Ca | Thay đổi duy nhất trong ca thử | Kết quả hoặc dấu hiệu cụ thể | Kiểm soát bắt buộc |
|---|---|---|---|
| T01 | Đích thiếu cả R05/R06 | EUR vẫn 220; toàn bộ chỉ bảy dòng; EUR còn bốn dòng, dương 250/âm -30 | Tập khóa và tổng theo dấu, không chỉ net |
| T02 | Đích đổi DocumentNumber của R04 thành 00900099, amount giữ 50 | Chín dòng, cùng count/tiền/dấu/ngày nhưng một khóa thiếu và một khóa thừa | Hiệu hai tập khóa |
| T03 | Đích đổi R01 thành 110 và R02 thành 90 | Count, khóa và mọi tổng nhóm ở mục 3.3 không đổi | So amount từng khóa |
| T04 | Dùng biên trên `<= 2027-02-02` | Thêm R11; mười dòng; EUR 310 | Biên ngày và khóa ngoài phạm vi |
| T05 | Bắt đầu từ 2027-01-30 | Thêm R10; mười dòng; EUR 290 | Giá trị filter hiệu lực, không chỉ nhãn UI |
| T06 | Bỏ CompanyCode khỏi định nghĩa khóa | R01/R07 có thể xung đột ở năm/chứng từ/dòng | Phát hiện collision; chặn, không chấp nhận một dòng thắng tùy thứ tự |
| T07 | Amount R04 thành null | Chín dòng, tám amount không-null; phần EUR cộng được 170 | Cổng null trước chứng nhận tổng |
| T08 | Currency R07 thành null | Một dòng 200 mất đơn vị; nhóm USD còn lại có net -40 | Cổng currency; không công bố -40 là tổng USD đầy đủ |
| T09 | Bỏ dòng bằng 0 R09 | Net USD vẫn 160; tám dòng, không còn dòng 0 | Count/tập khóa và count số 0 |
| T10 | Bỏ điều kiện POSTED | Thêm R12; EUR 280; mười dòng | Trạng thái và khóa kỳ vọng |
| T11 | Bỏ điều kiện ledger | Thêm R13; EUR 320; mười dòng | Phân bố ledger và contract |
| T12 | Đọc lẫn ERP_B | Thêm R14; EUR 330; mười dòng | SourceSystem trong selection, khóa và lineage |
| T13 | Nguồn live đổi R04 từ 50 lên 65 sau chuẩn S0 | Phiên S1 có EUR 235, vẫn chín khóa; không cùng SRC_S0 | Căn chỉnh phiên, không tự gọi là lỗi làm tròn |
| T14 | Chạy lại rồi append toàn bộ lát vào bảng hiện trạng | 18 dòng vật lý, chín khóa phân biệt; EUR 440/USD 320 | Uniqueness và chính sách chạy lại |
| T15 | U_1000 nhận nguyên kết quả U_ALL | Có ba khóa công ty 2000 và 160 USD ngoài quyền hợp đồng | Kiểm thử quyền ở đường đọc/export phù hợp |
| T16 | Preview chỉ trả R01–R05 nhưng được coi là hết nguồn | Năm dòng, EUR 245; thiếu R06–R09 | Bằng chứng hoàn tất phạm vi, không dùng preview làm full extract |

### 5.1. Phân biệt sai dữ liệu với chưa thể so sánh

Ở T13, giả sử chuẩn nguồn lấy từ S0 lúc 08:00Z, R04 thay đổi lúc 08:02Z, và lần đọc đích thực sự nhận trạng thái S1 lúc 08:05Z. Chênh 15 EUR có lời giải nghiệp vụ ở phiên khác. Đừng sửa amount đích về 50 chỉ để so khớp chuẩn cũ.

Có ba lựa chọn hợp lệ tùy khả năng hệ thống: đọc lại đúng S0 được giữ bất biến; tạo chuẩn S1 phù hợp và đối chiếu lại; hoặc dùng lịch sử thay đổi đủ tin cậy để căn chỉnh. Nếu không làm được, ghi **INCONCLUSIVE_VERSION**, chưa chứng nhận phần so số. Tên trạng thái này là quy ước của hồ sơ bài học, không phải trạng thái SAP chuẩn.

Ở T06, không có một tổng sai cố định nếu quy tắc giải quyết xung đột chưa được định nghĩa. Việc một công cụ giữ dòng đầu, dòng cuối hay báo lỗi phụ thuộc thiết kế. Kỳ vọng kiểm thử là phát hiện khóa chưa đủ và chặn quyết định, không đoán một kết quả ngẫu nhiên rồi đóng thành đáp án.

### 5.2. Khi phạm vi thật rỗng

Ở một ca riêng, đổi phạm vi ngày sang 03/02 và ghi thành contract mới; giữ các điều kiện khác cùng U_ALL thì fixture trả 0 dòng. Kết quả đó chỉ là “không có dòng trong SRC_S0 của phạm vi đã kiểm chứng”, chưa tự động là doanh thu bằng 0 của ngày ấy.

Phải tách được:

- Phạm vi hợp lệ, nguồn đủ mới/đầy đủ và thật sự không có dòng.
- Chọn sai hệ thống, ngày, công ty hoặc tình trạng khiến không có dòng.
- Không có quyền đọc hoặc dịch vụ báo lỗi nhưng giao diện hiển thị trống.
- Preview chưa tải, request chưa hoàn tất hoặc dữ liệu đích còn chờ xử lý.

Đặt ca kiểm thử có dòng đã biết để xác nhận đường đọc trước khi diễn giải ca rỗng. Không mở rộng quyền hoặc bỏ filter tùy tiện để “xem có dữ liệu không”.

## 6. Lưu hồ sơ để người khác kiểm tra lại được

### 6.1. Một gói bằng chứng đủ dùng

Gói kết quả nên có bốn phần tách biệt:

1. **Contract và danh tính kỹ thuật.** Hệ thống/tenant/edition/release, object/mapping version, connection/interface/mode, phạm vi, projection, quyền và phiên.
2. **Bằng chứng thực thi.** Run/request ID, thời điểm, điều kiện hoàn tất, log lỗi và count kỹ thuật có chú giải. Dẫn vị trí được phép truy cập thay vì chép mọi log vào chat.
3. **Bằng chứng dữ liệu.** Số kiểm soát nguồn/đích, tập khóa chênh, khác field theo khóa, bản trích xuất hoặc phương án tái kiểm tra được duyệt; checksum nếu dùng.
4. **Kết luận có trách nhiệm.** PASS/FAIL/BLOCKED/chưa so được phiên, ca nào đã thử, phần chưa thử, người xử lý, cách sửa và ID lần retest.

Bảng kết quả tối thiểu của ca chuẩn trong bài:

```text
EvidencePackage: SMALL-READ-S0-01
Contract: SMALL-READ-V1
SourceVersion: SRC_S0
TargetVersion: TGT_RUN_01
Identity: U_ALL
ExpectedRows / ActualRows: 9 / 9
ExpectedDistinctKeys / ActualDistinctKeys: 9 / 9
MissingKeys / ExtraKeys / DuplicateKeys: 0 / 0 / 0
RequiredNulls / FieldMismatches: 0 / 0
1000 EUR: positive 275.00; negative -55.00; net 220.00; rows 6
2000 USD: positive 200.00; negative -40.00; net 160.00; rows 3; zeros 1
Completion: đủ phạm vi SRC_S0 theo cơ chế đã ghi, không pending/error bỏ qua
Conclusion: PASS đối chiếu fixture S0, không phải xác nhận runtime SAP
NotCovered: full production, delta, recovery dài hạn, tải lớn, kiểu dữ liệu khác
```

Nếu kết quả thực khác, giữ nguyên kỳ vọng và ghi quan sát thực, không sửa oracle theo số đích. Nếu phát hiện định nghĩa chuẩn sai, tạo phiên contract mới có lý do và tính lại cả hai bên; giữ kết luận cũ để người đọc hiểu việc đổi chuẩn.

### 6.2. Bằng chứng phải có cùng biên quyền với người nhận

Dữ liệu thử vẫn có thể nhạy cảm khi dùng chứng từ thật. Không đưa mật khẩu, access token, cookie, private key hoặc chuỗi kết nối chứa bí mật vào manifest, ảnh chụp, tên file hoặc báo cáo lỗi. Các chi tiết ấy không cần để chứng minh 220 EUR.

Chỉ lưu trường phục vụ kiểm chứng. Khóa chứng từ có thể cũng là dữ liệu bị hạn chế; một người được xem tổng chưa chắc được xem tất cả khóa hoặc nhóm ngoài quyền. Chia gói chi tiết cho vai trò kiểm thử được phép và gói kết luận đã lược dữ liệu cho người khác theo chính sách; không dùng file export rộng quyền làm cách lách phân quyền ứng dụng.

Thời hạn giữ, nơi lưu và người được đọc phải theo quy định tổ chức. Nếu thay khóa bằng mã giả cho bài tập, vẫn cần mapping kiểm chứng được quản lý đúng quyền khi làm thật; không gọi dữ liệu đã ẩn tên là hoàn toàn vô danh chỉ vì không có tên khách hàng.

### 6.3. Không lấy một lần thử làm kế hoạch tải lớn

Một lát nhỏ có thời gian chạy dài do khởi tạo không đồng nghĩa tốc độ mỗi dòng sẽ giữ nguyên khi tăng tải; ngược lại, vài dòng nhanh không chứng minh các phép join/selection sẽ mở rộng tốt. Đo lại theo từng mục tiêu hiệu năng trong bước riêng, với ngân sách nguồn được chấp thuận.

Không tăng thread, mở toàn bộ công ty hoặc bỏ filter chỉ vì lần nhỏ đã thành công. Nếu đang thử replication flow, chọn đúng mode được hỗ trợ. [Configure the Run Settings of a Replication Flow](https://help.sap.com/docs/SAP_DATASPHERE/c8a54ee704e94e15926551293243fd1d/3f5ba0c5ae3944c1b7279bb989a2a5b5.html) nêu điều kiện của từng thiết lập; không chọn Delta Only để né initial rồi chứng nhận đầy đủ một đích chưa có lịch sử.

Với remote table, tài liệu [Previewing, Filtering and Reordering Remote Tables Data](https://help.sap.com/docs/SAP_DATASPHERE/c8a54ee704e94e15926551293243fd1d/00d5fe633e24435f8c2b331f7e101fd6.html) có lưu ý về ảnh hưởng khi preview nguồn lớn. Vì vậy, ngay cả hành động “chỉ xem thử” cũng cần cân nhắc tài nguyên và khả năng connection, không được xem là miễn phí.

## Lỗi thường gặp và cách sửa

| Sai lầm | Hệ quả hoặc dấu hiệu | Cách sửa có thể kiểm chứng |
|---|---|---|
| Chụp vài dòng preview rồi ghi “nguồn đủ” | T16 bỏ nhiều khóa mà không có bằng chứng hết phạm vi | Ghi giới hạn preview, chạy phép đọc hữu hạn được hỗ trợ và xác nhận hoàn tất |
| Lấy số đích làm chuẩn nguồn | Lỗi mất cùng cặp ở cả hai phép so có thể tự khớp | Tạo oracle độc lập từ đúng nguồn/phiên/quyền |
| Chỉ so tổng ròng | T01/T09 không đổi tiền nhưng thiếu dòng | So count, khóa, số 0 và tổng theo dấu |
| So count và tổng nhưng không so field theo khóa | T03 chuyển 10 EUR giữa hai dòng vẫn qua | Giữ đủ khóa và so amount cùng các field bắt buộc theo khóa |
| Bỏ công ty/hệ thống/ledger khỏi khóa | Gộp nhầm dòng khác nguồn hoặc phạm vi | Chốt hạt từ metadata, kiểm collision trước khi nạp đích |
| Chuyển khóa thành số hoặc nối chuỗi không quy ước | Mất 0 đầu hoặc tạo va chạm định danh | Giữ kiểu/độ dài phù hợp, so nhiều cột và lưu canonicalization rõ ràng |
| Cộng EUR và USD rồi gắn một nhãn tiền | Một số nhìn hợp lý nhưng không có nghĩa | Giữ từng nhóm tiền; chỉ quy đổi khi có contract riêng |
| Đổi null thành 0 trước kiểm chất lượng | T07 tạo phần tổng 170 như thể đủ | Đếm null, chỉ rõ khóa lỗi, chặn chứng nhận trước khi sửa |
| Hiểu filter đích là giảm tải nguồn | Vẫn đọc rộng hoặc tốn tài nguyên ngoài dự kiến | Xác minh tầng áp dụng và hỗ trợ pushdown/selection của tuyến |
| So nguồn live với đích của phiên khác | T13 bị gọi nhầm lỗi tính toán | Căn chỉnh phiên hoặc ghi chưa so sánh được; không sửa số để ép khớp |
| Append nguyên lát initial khi thử lại | T14 nhân tiền và số dòng | Dùng vùng thử/semantics chạy lại được duyệt, kiểm uniqueness và phiên |
| Xem log thành công là mọi dữ liệu đúng | Dữ liệu thiếu/ngoài quyền vẫn có thể tới đích | Giữ log nhưng thêm cổng nghiệp vụ, tập khóa và kiểm thử quyền |
| Lấy U_ALL làm chuẩn cho mọi người dùng | U_1000 có thể bị lộ dữ liệu 2000 | Tính kỳ vọng theo danh tính và thử cả đường export được phép |
| Tăng phạm vi/tải sau một lần nhỏ đúng | Gây áp lực nguồn hoặc kết luận vượt bằng chứng | Lập bước thử tiếp có điều kiện, không tự mở rộng hoặc chỉnh tài nguyên |

## Bài thực hành

Các bài dưới đây độc lập, dùng fixture và SMALL-READ-V1 của mục 3 trừ khi đề nói khác. Chưa cần hệ thống SAP. Khi thực hiện trên hệ thống thật, chỉ dùng môi trường, tài khoản và dữ liệu thử được cấp phép.

### Bài 1 — Viết selection và bảng kiểm soát

Một người ghi phạm vi là “hai ngày giao tháng, hai công ty, chứng từ đã ghi”.

1. Viết lại selection đầy đủ theo contract, gồm hệ thống, ledger, năm, hai biên ngày, trạng thái và phạm vi công ty.
2. Nêu tập ID được chọn, số dòng, khóa phân biệt và các tổng đúng theo tiền.
3. Giải thích vì sao R11 không được chọn dù ngày 02/02 là một ngày có chứng từ.
4. Nêu một kết luận mà phép thử này chưa chứng minh.

### Bài 2 — Tổng đúng nhưng thiếu dữ liệu

Một đích trả đúng các dòng chuẩn trừ R05/R06. Một đích khác chỉ bỏ R09.

1. Tính số dòng và tổng theo tiền của từng đích.
2. Ở đích thứ nhất, tính lại tổng dương/âm EUR và so với chuẩn.
3. Viết một điều kiện Given–When–Then bắt được cả hai kiểu lỗi mà không tự tạo dòng bù.

### Bài 3 — Cùng count, khóa và tổng vẫn có thể sai

Đích giữ đủ R01–R09 nhưng R01 là 110 EUR và R02 là 90 EUR. Mọi field khác đúng.

1. Những kiểm soát nào trong mục 3.3 vẫn khớp?
2. Bảng chênh theo khóa phải có những dòng nào và delta `đích - nguồn` bao nhiêu?
3. Đề xuất một cách sửa và một retest không thay đổi dữ liệu nguồn.

### Bài 4 — Null, quyền và phạm vi bằng chứng

Ca A: R04 có amount null ở đích. Ca B: tài khoản U_1000 nhận nguyên chín dòng của U_ALL. Hai ca độc lập.

1. Ca A có count vật lý, count amount không-null và phần EUR cộng được bằng bao nhiêu? Có ký đủ không?
2. Ca B đúng ra phải có tập ID và số tiền nào? Tên của ba khóa ngoài quyền trong fixture là gì?
3. Mô tả nội dung tối thiểu gửi cho người xử lý mapping ở A và người xử lý quyền ở B, không gửi bí mật hoặc dữ liệu rộng hơn cần thiết.

### Bài 5 — Nguồn thay đổi giữa hai lần đọc

Chuẩn SRC_S0 có R04=50 EUR. Lúc 08:02Z nguồn đổi R04 thành 65 EUR; nguồn mới S1 khác S0 chỉ ở field ấy. Đích được đọc lúc 08:05Z và khớp S1. Người kiểm thử vẫn so với chuẩn S0.

1. Tính hai tổng EUR và delta; các số USD và count có đổi không?
2. Kết luận nào được phép: pipeline sai, pipeline đúng toàn bộ, hay chưa đủ căn cứ so cùng phiên? Giải thích phạm vi.
3. Nêu hai cách tiếp tục đối chiếu mà không sửa số đích về giá trị cũ chỉ để khớp.

### Bài 6 — Điền quyết định bàn giao

Bạn có một preview năm dòng R01–R05, một ảnh monitor ghi thành công, và một file không có contract/phiên nguồn. Người quản lý muốn ghi “đọc đủ hai ngày, đủ cơ sở production”.

1. Tính tổng của năm dòng preview và nêu vì sao nó không phải tổng chuẩn của phạm vi.
2. Liệt kê ít nhất năm bằng chứng còn thiếu.
3. Viết kết luận ngắn thay thế có một việc cần làm tiếp và giới hạn rõ ràng; không nhận đã chạy runtime nếu bạn chỉ dùng fixture.

## Gợi ý đáp án và cách tự đối chiếu

<details>
<summary>Mở đáp án sáu bài thực hành</summary>

**Bài 1.** `SourceSystem=ERP_QA`, `Ledger=0L`, `CompanyCode IN (1000,2000)`, `FiscalYear=2027`, `PostingDate >= 2027-01-31 AND PostingDate < 2027-02-02`, `BusinessStatus=POSTED`, dùng SRC_S0 và U_ALL. Tập R01–R09 có chín dòng/chín khóa; 1000 có 220 EUR, dương 275/âm -55; 2000 có 160 USD, dương 200/âm -40 và một dòng 0. R11 đúng biên trên loại trừ nên không thuộc hai ngày 31/01–01/02. Chưa chứng minh delta hoặc khả năng tải production là một giới hạn hợp lệ.

**Bài 2.** Đích thứ nhất còn bảy dòng, EUR 220 và USD 160; EUR dương 250, âm -30, khác chuẩn 275/-55. Đích thứ hai còn tám dòng, EUR 220 và USD 160, nhưng thiếu một khóa và count số 0 giảm 1→0. GWT mẫu: Given nguồn S0 có chín khóa và cặp/dòng 0 hợp lệ, When thu nhận trọn SMALL-READ-V1, Then tập thiếu/thừa rỗng, count vật lý=distinct=9, count số 0=1 và các tổng theo dấu khớp; nếu thiếu R05/R06 hoặc R09 thì FAIL dù net theo tiền bằng chuẩn. Sửa nguyên nhân mất dòng và retest phiên mới, không thêm khoản tiền giả.

**Bài 3.** Count, distinct, tập khóa, count theo dấu, tổng dương/âm, nhóm công ty/tiền/ngày đều vẫn khớp vì R01/R02 cùng công ty, tiền, ngày và đều dương. Bảng chênh có R01: 110−120=−10 EUR; R02: 90−80=+10 EUR. Tổng delta bằng 0 không xóa hai lỗi. Kiểm tra mapping/lookup đã phân bổ sai theo khóa, sửa ở tầng gây lỗi, nạp lại SRC_S0 theo quy trình thử được duyệt; retest phải trả R01=120, R02=80 và không còn khác field, không chỉ trả tổng 220.

**Bài 4.** A: chín dòng, tám amount không-null; phần EUR cộng được 170, USD vẫn 160. Chưa ký đầy đủ; giữ khóa R04, null/error, mapping version, phiên và dấu vết chạy phù hợp quyền để xử lý. Không giả null=0. B: U_1000 chỉ R01–R06, sáu dòng/220 EUR, không có tổng USD; ba dòng R07/R08/R09 ngoài phạm vi contract của danh tính này. Hồ sơ quyền ghi expected/actual, đường đọc/export và danh tính kiểm thử theo chính sách, chỉ chia sẻ chi tiết chứng từ cho người xử lý được phép; không gửi mật khẩu hoặc nguyên bản dữ liệu rộng quyền cho người không được đọc.

**Bài 5.** S0 là 220 EUR; S1 là 235 EUR; delta +15 EUR. USD vẫn 160; hai trạng thái vẫn chín dòng/chín khóa. Chưa có căn cứ kết luận lỗi khi so khác phiên, cũng chưa thể từ sự phù hợp S1 tự xác nhận toàn bộ pipeline. Có thể đối chiếu đích thật sự của S0 với snapshot S0 được giữ, hoặc lập oracle S1 rồi chứng minh đích đã bắt kịp đúng S1; một lịch sử đủ căn chỉnh là phương án khác nếu hỗ trợ. Không thay R04 ở đích về 50 để làm qua kiểm soát cũ.

**Bài 6.** Năm dòng cộng 120+80−30+50+25=245 EUR; thiếu R06 âm -25 cùng toàn bộ ba dòng USD nên không phải kết quả đủ R01–R09. Thiếu contract, source/target version, đúng object/route/mode và hỗ trợ, danh tính/quyền, điều kiện hoàn tất, tập khóa, trường/null, chuẩn độc lập và kết quả theo tiền/dấu là các ví dụ. Kết luận mẫu: “Mới quan sát preview năm dòng và trạng thái kỹ thuật; chưa chứng minh đủ phạm vi hai ngày. Cần đóng contract/phiên và chạy đối chiếu chín khóa cùng số kiểm soát theo tiền trước khi xét bước thử tiếp. Kết quả fixture chưa xác nhận runtime SAP hoặc production.”

</details>

## Câu hỏi tự kiểm tra

1. Vì sao giới hạn hiển thị preview không nhất thiết là giới hạn đọc tại nguồn?
2. Khi nào một count kỹ thuật của luồng không thể so trực tiếp với số dòng hiện trạng ở đích?
3. Vì sao cần kiểm trùng riêng dù phép hiệu hai tập khóa trả rỗng?
4. Hai bản export có cùng hash có đủ chứng minh đọc đủ nguồn không?
5. Tại sao `MAX(ChangedAt)` bằng nhau vẫn chưa bảo đảm hai tập dữ liệu đầy đủ và cùng trạng thái?
6. Một kết quả rỗng cần phân biệt những nguyên nhân nào trước khi đổi thành số 0?
7. Có nên mở rộng quyền cho U_1000 để kết quả khớp U_ALL khi nghiệm thu không?

<details>
<summary>Mở gợi ý tự kiểm tra</summary>

1. Preview có thể giới hạn phần trình bày sau khi nguồn đã xử lý nhiều dữ liệu; khả năng pushdown, filter và count phụ thuộc đường/adapter. Phải xác minh tầng áp dụng và điều kiện hoàn tất riêng.
2. Khi count đo sự kiện/bản ảnh/batch truyền thay vì số dòng hiện trạng cuối, hoặc khi lọc/merge/biến đổi thay đổi quan hệ số dòng. Cần chú giải semantics từng count và dùng đúng kỳ vọng, không ép bằng nhau máy móc.
3. Phép so tập loại bỏ thông tin multiplicity. Hai bản sao cùng khóa vẫn có cùng tập khóa; count vật lý và query trùng mới làm lộ T14.
4. Không. Có thể hai file đều từ cùng selection sai hoặc đều thiếu dữ liệu. Hash giúp nhận diện nội dung theo quy ước; vẫn cần chuẩn nguồn, contract, count và tập khóa độc lập.
5. Một dòng mới nhất có mặt không chứng minh các dòng khác chưa bị mất; một field không đổi timestamp cũng có thể thay đổi theo cơ chế nguồn cụ thể. Phải dùng căn cứ phiên và ngữ nghĩa thay đổi đã kiểm chứng.
6. Phạm vi thật rỗng; filter/hệ thống sai; quyền không cho đọc; lỗi/timeout/preview chưa hoàn tất; dữ liệu đích chưa sẵn sàng. Chỉ “không thấy dòng” không đủ phân biệt.
7. Không. Kỳ vọng phải theo quyền đã duyệt. Nếu phát sinh yêu cầu công bố rộng hơn thì là một thiết kế và phê duyệt riêng, không phải thao tác chữa phép đối chiếu.

</details>

## Checklist nghiệm thu phép đọc nhỏ

- [ ] Mục đích thử và những điều chưa chứng minh đã được ghi rõ.
- [ ] Đối tượng, edition/release, source–interface–consumer và mode có bằng chứng phù hợp.
- [ ] Phạm vi hữu hạn được chủ nguồn chấp thuận, có giới hạn tài nguyên/thời gian và điều kiện dừng.
- [ ] Projection giữ đủ khóa, trường selection, amount/currency và lineage cần thiết, không thu dư dữ liệu nhạy cảm.
- [ ] Hạt và khóa đầy đủ đã được xác nhận; mã chuỗi không mất số 0 đầu.
- [ ] Bộ lọc, toán tử biên ngày, trạng thái và tầng áp dụng được ghi cụ thể.
- [ ] Nguồn chuẩn và đích đối chiếu có căn cứ cùng phiên; chưa căn chỉnh được thì chưa ký so số.
- [ ] Điều kiện hoàn tất không dựa riêng vào số dòng preview hoặc một ảnh màu xanh.
- [ ] Count vật lý, distinct, null và trùng được kiểm trước khi tin tổng.
- [ ] Tập khóa thiếu/thừa và khác field theo khóa đã được đối chiếu.
- [ ] Tiền được kiểm theo từng đơn vị; dòng âm, dòng 0 và cặp triệt tiêu không bị loại sai.
- [ ] Count kỹ thuật của từng tầng có chú giải, không bị nhầm với số dòng hiện trạng.
- [ ] Có ít nhất một ca ngoại lệ và retest giữ cả quan sát cũ lẫn kết quả sửa.
- [ ] Kỳ vọng quyền được tách theo danh tính và kiểm ở các đường tiêu thụ liên quan.
- [ ] Gói bằng chứng có contract/run/version, người xử lý và giới hạn ký; không chứa bí mật truy cập.
- [ ] Kết luận fixture, runtime và khả năng mở rộng được tách biệt, không tự chốt production.

## Tài liệu tham khảo

Nguồn chính thức dưới đây hỗ trợ các khả năng sản phẩm/cú pháp cụ thể. Fixture, contract, mã cổng, biểu mẫu và phép tính trong bài được tự thiết kế cho học tập; không phải dữ liệu SAP hay cam kết sản phẩm. Chọn đúng release, connection và loại đối tượng trước khi áp dụng.

1. [SAP Help — Viewing Object Data](https://help.sap.com/docs/SAP_DATASPHERE/c8a54ee704e94e15926551293243fd1d/b338e4aa7e7e494eb68c383720ebfd3a.html): các vị trí xem dữ liệu và giới hạn preview liên quan.
2. [SAP Help — Previewing, Filtering and Reordering Remote Tables Data](https://help.sap.com/docs/SAP_DATASPHERE/c8a54ee704e94e15926551293243fd1d/00d5fe633e24435f8c2b331f7e101fd6.html): khả năng preview/filter theo connection và lưu ý tác động nguồn lớn.
3. [SAP Help — Restrict Remote Table Data Loads](https://help.sap.com/docs/SAP_DATASPHERE/be5967d099974c69b77f4549425ca4c0/bd1ece5c9f78444c87708ef11eed0a31.html): projection, filter và điều kiện của đường remote table, không mặc định áp cho mọi flow.
4. [SAP Help — Select Source and Target Connections for Replication Flows](https://help.sap.com/docs/SAP_DATASPHERE/c8a54ee704e94e15926551293243fd1d/10891192186c4920b08939a7b46adc79.html): ma trận nguồn/đích/chế độ cần kiểm trước khi thử.
5. [SAP Help — Monitoring Flows](https://help.sap.com/docs/SAP_DATASPHERE/be5967d099974c69b77f4549425ca4c0/b661ea0766a24c7d839df950330a89fd.html): trạng thái, lần chạy và bằng chứng kỹ thuật trong monitor.
6. [SAP Help — Configure the Run Settings of a Replication Flow](https://help.sap.com/docs/SAP_DATASPHERE/c8a54ee704e94e15926551293243fd1d/3f5ba0c5ae3944c1b7279bb989a2a5b5.html): load type và các giới hạn thiết lập theo nguồn/đích.
7. [SAP Help — SAP HANA Cloud SQL Reference, SELECT Statement](https://help.sap.com/docs/HANA_CLOUD_DATABASE/c1d3f60099654ecfb3fe36ac93c121bb/20fcf24075191014a89e9dc7b8408b26.html): cú pháp truy vấn, nhóm và phép tập cho logic đối chiếu SQL minh họa.
