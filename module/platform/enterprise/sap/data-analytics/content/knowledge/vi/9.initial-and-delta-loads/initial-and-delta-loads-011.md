# Nghiệm thu delta qua chuỗi tạo, sửa, đảo và nạp lại

> **Trọng tâm bài học:** nghiệm thu một luồng delta bằng trạng thái từng dòng sau cả chuỗi tạo mới, sửa thuộc tính, đảo nghiệp vụ và giao nhận lại. **Nguyên tắc cốt lõi:** trạng thái tốt của job và tổng tiền khớp chưa chứng minh báo cáo đúng; cần đối chiếu khóa, giá trị, thuộc tính, phạm vi quyền và biên đã áp dụng, rồi kiểm chứng chạy lại không sinh thêm nghiệp vụ.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Viết hợp đồng nghiệm thu tách sự kiện nghiệp vụ, bản tin delta, hiện trạng ở đích và phiên công bố.
2. Tính oracle theo từng mốc của một chuỗi có tạo, sửa không đổi tiền, đảo âm và cặp dòng triệt tiêu.
3. Bắt lỗi mất dòng, nhân dòng, cộng nhầm after-image và giữ thuộc tính cũ dù số cuối vẫn khớp.
4. Thiết kế ca phát lại, gián đoạn, dữ liệu đến muộn và xóa kỹ thuật mà không làm sai chứng từ đã ghi sổ.
5. Lập bộ bằng chứng có điều kiện ký, retest và giới hạn rõ ràng, từ nguồn SAP tới báo cáo và quyền người xem.

## 1. Nghiệm thu một chuỗi, không nghiệm thu bốn nút thao tác

Một đội dự án có thể chứng minh riêng rằng initial lấy được dữ liệu, một chứng từ mới đi tới đích, một bản cập nhật đổi được tên và một lần chạy lại không báo lỗi. Bốn ảnh chụp ấy vẫn chưa trả lời được câu hỏi quan trọng: **sau khi các việc xảy ra liên tiếp trên cùng tập khóa, người dùng có thấy đúng trạng thái nghiệp vụ tại một biên xác định không?**

Ví dụ, initial nhận hóa đơn gốc. Lượt kế tiếp nhận bản ảnh đổi mô tả của chính hóa đơn ấy. Nếu đích append bản ảnh như một khoản tiền mới, phép thử tạo mới có thể đã đạt nhưng báo cáo bắt đầu nhân tiền từ bước sửa. Khi bản đảo đến, một bộ lọc loại số âm lại che lỗi theo cách khác. Chạy lại còn có thể nhân cả dòng sai lẫn dòng bù. Tổng ròng đôi khi quay về đúng, nhưng đường truy vết đã hỏng.

Đơn vị nghiệm thu vì vậy là **một hợp đồng nguồn–đường đọc–đích–ngữ nghĩa–quyền**, được thử qua một chuỗi có trạng thái đầu và oracle sau mỗi bước. Bài không dạy lại cách tạo connection hay cấu hình CDC; bài tập trung vào cách chứng minh các thành phần đã chọn phối hợp đúng.

Toàn bộ mã đối tượng, số chứng từ, thứ tự, nhóm và số liệu bên dưới là **dữ liệu học tập tự thiết kế**. Không có thao tác nào đã được thực hiện trên SAP thật. Các bản tin logic không phải payload chuẩn RFC, OData, CDS CDC hay 0RECORDMODE. Không dùng bài này để sửa tiền, xóa hoặc tạo bút toán trên hệ thống sản xuất.

### 1.1. Bốn lớp phải được nhận diện riêng

| Lớp | Câu hỏi nghiệm thu | Bằng chứng cần có |
|---|---|---|
| Nguồn nghiệp vụ/nguồn phân loại | Điều gì thực sự đã đổi, thuộc chứng từ hay thuộc tính giải thích? | Khóa và giá trị trước/sau; quan hệ đảo; nguồn thuộc tính |
| Đường delta | Consumer nhận cách biểu diễn nào và đến biên nào? | Đối tượng nguồn, giao diện, batch/request, ngữ nghĩa bản ảnh, thứ tự phù hợp |
| Trạng thái đã áp dụng | Những dòng nào đã được ghi bền vững vào sản phẩm đích? | Bản hiện trạng, khóa duy nhất, giá trị/thuộc tính, điểm applied có căn cứ |
| Sản phẩm được công bố | Người dùng nào thấy phiên nào qua báo cáo/export? | Phiên công bố, ngữ cảnh, danh tính và kết quả theo quyền |

Một số lượng “records processed” ở lớp thứ hai không mặc định bằng số chứng từ duy nhất ở lớp thứ ba. Một dòng nguồn có thể được chuyển nhiều lần khi sửa hoặc phát lại. Ngược lại, một request không làm thay đổi tổng vẫn có thể phải đổi phân loại hoặc thêm hai khóa hợp lệ.

### 1.2. Không đồng nhất sửa và đảo

Với chứng từ kế toán đã ghi sổ, không thiết kế phép thử bằng cách đổi trực tiếp số tiền của một bút toán đã hạch toán. Tài liệu SAP về quản lý journal entry phân biệt các chỉnh sửa được phép với việc tạo chứng từ đảo; chứng từ gốc vẫn có đường truy vết. Trong fixture, bước “sửa” gồm **mô tả và nguồn phân loại phân tích**, không sửa số tiền FI. Bước “đảo” tạo một dòng nghiệp vụ âm mới có khóa riêng.

Cũng không đồng nhất bản đảo nghiệp vụ với reverse image kỹ thuật của delta. Tên gần giống không làm hai việc có cùng semantics. Một dòng có `SignedValue=-200` vẫn có thể là một đối tượng đang tồn tại hợp lệ cần giữ ở đích.

## 2. Chốt hợp đồng và bộ bằng chứng trước khi chạy

### 2.1. Phiếu phạm vi DELTA-CHAIN-V1

Bộ thử dùng một nguồn tài liệu phân tích giả lập, tổng hợp giá trị có dấu của các dòng thuộc tháng 01/2027. Đây là measure học tập, không phải một báo cáo tài chính chuẩn được SAP chứng nhận.

```text
Contract: DELTA-CHAIN-V1
Generation: EDU-G1
SourceSystem / Client / Ledger: EDU1 / 100 / 0L
FiscalYear: 2027
PostingDate range: [2027-01-01, 2027-02-01)
CompanyCode: A100, B200
Currency: EUR, giữ 2 chữ số thập phân
Measure: SUM(SignedValue) của mọi dòng tài liệu trong phạm vi fixture
Dấu âm: đã nằm trong SignedValue, không nhân dấu lần nữa
Sản phẩm đích: hiện trạng duy nhất theo khóa, không phải log mọi lần giao
Sản phẩm công bố: phiên bất biến có biên nguồn và quyền xác định
Cửa sổ initial: nghiệm thu riêng; chưa công bố là đã bắt kịp khi còn backlog
Độ mới sau catch-up: từ commit thay đổi tới phiên chứa thay đổi, tối đa 300 giây
Độ chính xác fixture: số thập phân chính xác, không đặt dung sai để bỏ lỗi
SupportStatus của tuyến SAP thật: NOT_TESTED trong bài học này
```

`EDU-G1`, tên measure và cột là tên logic của bộ thử. Khi triển khai, nhóm dự án phải thay bằng mapping tới trường được phép dùng và ghi phiên bản hệ thống thực tế. Không chỉ đổi tên contract rồi coi đã có bằng chứng nguồn hỗ trợ delta.

### 2.2. Khóa dòng, khóa giao nhận và phiên bản không thay thế nhau

Khóa hiện trạng của fixture gồm bảy thành phần:

```text
(SourceSystem, Client, Ledger, CompanyCode,
 FiscalYear, DocumentNo, LineNo)
```

Tất cả thành phần khóa bắt buộc, được bảo toàn kiểu và số 0 đầu. `R01` đến `R13` chỉ là bí danh dùng đọc bảng; không được làm khóa duy nhất cho hệ thật. `RunId` không nằm trong khóa hiện trạng, vì cùng một dòng nhận ở run khác vẫn là dòng đó. `ReferenceDocument` cũng không thay khóa: hai điều chỉnh có thể cùng tham chiếu hóa đơn gốc nhưng là hai dòng hợp lệ.

Fixture dùng `SourceSeq` tăng trong **cùng EDU-G1** để diễn tả thứ tự được tác giả quy định. Nó không phải TSN hay một token chuẩn của mọi nguồn SAP. Quy tắc thực tế phải dựa vào hợp đồng thứ tự/serialization và continuation của đúng nguồn–consumer; không tự tạo một số thứ tự từ giờ máy nhận.

Mỗi lượt giao còn cần định danh batch/request và phiên mapping để nối về bằng chứng. Raw có thể giữ nhiều lần giao cho mục đích kiểm tra, nhưng báo cáo hiện trạng không được SUM trực tiếp toàn bộ raw ấy.

### 2.3. Những thông tin phải được khóa cùng oracle

- Edition, release, object nguồn, connection/interface và consumer cụ thể; load mode được cả hai đầu hỗ trợ.
- Trạng thái extraction/delta, điều kiện CDC hoặc cơ chế khác, loại thay đổi nào có/không có bằng chứng.
- Hạt dữ liệu, khóa, amount–currency, vai trò ngày, trạng thái và nguồn phân loại.
- Ngữ nghĩa after-image, additive image, before/reverse/delete nếu tuyến có; cách đích xử lý đúng từng loại.
- Biên baseline, thứ tự/định danh thay đổi, biên nhận, biên đã áp dụng và phiên đã công bố.
- Danh tính thu nhận và danh tính xem báo cáo; đường đọc raw, model, story và export được phép.
- Chính sách khi mất đoạn, thiếu field, khác schema hoặc không xác định được thứ tự.

SAP Datasphere có ma trận nguồn–đích–load type; không suy hỗ trợ của một CDS hoặc một mode từ việc connection tồn tại. Với BW/4HANA, loại bản ảnh và serialization ảnh hưởng cách cập nhật target. Hồ sơ nghiệm thu phải giữ khác biệt đó, không áp một mã giả upsert cho mọi luồng.

### 2.4. Đường đi của một kết luận có căn cứ

```mermaid
flowchart TD
    A["Chốt tuyến và phạm vi được hỗ trợ"] --> B["Đóng băng contract và baseline"]
    B --> C["Tính oracle từng mốc độc lập"]
    C --> D["Thực hiện chuỗi trên dữ liệu thử"]
    D --> E["Giữ request và ngữ nghĩa delta"]
    E --> F["Xác định biên đã áp dụng bền vững"]
    F --> G["So khóa và field từng dòng"]
    G --> H["So tiền theo dấu và nhóm"]
    H --> I["Thử replay và phục hồi"]
    I --> J["Thử quyền và phiên công bố"]
    J --> K{"Đủ bằng chứng trong phạm vi?"}
    K -->|"Có"| L["Ký phạm vi đã quan sát"]
    K -->|"Không"| M["Chặn công bố và giữ lỗi"]
    M --> N["Sửa đúng tầng và chạy retest"]
    N --> F
```

Sơ đồ là quy trình kiểm chứng của bài, không phải một màn hình hay workflow mặc định SAP.

## 3. Ví dụ hoàn chỉnh: chuỗi tạo, sửa, đảo và phát lại

### 3.1. Baseline S0 tại biên C0

Tất cả dòng trong bảng có `SourceSystem=EDU1`, `Client=100`, `Ledger=0L`, `FiscalYear=2027`, `LineNo=010`, `PostingDate=2027-01-31`, `Currency=EUR`. Những giá trị chung này vẫn là dữ liệu phải giữ; không được bỏ khỏi khóa vì bảng trình bày đã rút gọn.

`ReviewGroup` là thuộc tính phân loại của nguồn phân tích giả lập, không phải lời khẳng định một trường FI có thể sửa tự do. `DocText` là mô tả để minh họa thay đổi không làm đổi tiền. Mọi dòng S0 có phiên trạng thái logic 100.

| Bí danh | Công ty | DocumentNo | SignedValue EUR | ReviewGroup | DocText | Tham chiếu đảo |
|---|---|---|---:|---|---|---|
| R01 | A100 | 71001 | 150.00 | RETAIL | INV-A1 | Không có |
| R02 | A100 | 71002 | 90.00 | RETAIL | INV-A2 | Không có |
| R03 | A100 | 71003 | -30.00 | WHOLESALE | CREDIT-A | Không có |
| R04 | A100 | 71004 | 40.00 | WHOLESALE | ADJUST-A | Không có |
| R05 | B200 | 72001 | 200.00 | PROJECT | INV-B1 | Chưa có chứng từ đảo |
| R06 | B200 | 72002 | 60.00 | RETAIL | INV-B2 | Không có |
| R07 | B200 | 72003 | 25.00 | WHOLESALE | PAIR-B1 | Không có |
| R08 | B200 | 72004 | -25.00 | WHOLESALE | PAIR-B2 | Không có |

S0 có tám dòng vật lý, tám khóa phân biệt. Số kiểm soát:

```text
A100 = 150 + 90 - 30 + 40                 = 250.00 EUR
B200 = 200 + 60 + 25 - 25                 = 260.00 EUR
Tổng dương = 150 + 90 + 40 + 200 + 60 + 25 = 565.00 EUR
Tổng âm = -30 - 25                        = -55.00 EUR
Tổng ròng                                = 510.00 EUR
Nhóm RETAIL / WHOLESALE / PROJECT         = 300.00 / 10.00 / 200.00 EUR
```

R07/R08 là hai dòng hợp lệ dù tổng bằng 0. Không lấy “net không đổi” làm lý do không cần lưu chúng. Chính hai dòng này làm phép thử khó hơn một tập chỉ có số dương.

### 3.2. Chuỗi thay đổi có thẩm quyền của fixture

Mọi giờ dưới đây là giờ Việt Nam `+07:00`. Cột thời gian phục vụ nhật ký thử; `SourceSeq` mới là quy ước thứ tự trong fixture. C02 và C03 chứa nhiều thay đổi cùng một mốc nghiệp vụ; consumer phải xử lý đủ phần được ghi trước khi công bố oracle của mốc đó.

| Seq | Mốc | Commit nguồn | Thay đổi logic | Bản hiện trạng cần đạt |
|---:|---|---|---|---|
| 101 | C01 | 31/01/2027 17:01:00 | Tạo R09, A100/71005, +70 EUR, RETAIL, text INV-A3 | Thêm một khóa, không đụng tám dòng cũ |
| 102 | C02 | 31/01/2027 17:02:00 | R02 đổi ReviewGroup từ RETAIL sang PROJECT | R02 vẫn +90; chỉ đổi phân loại và phiên |
| 103 | C02 | 31/01/2027 17:02:00 | R01 đổi DocText thành INV-A1-REVIEWED | R01 vẫn +150 và RETAIL; text mới phải tới đích |
| 104 | C03 | 31/01/2027 17:03:00 | Tạo R10, B200/72005, -200 EUR, PROJECT, text REV-B1, tham chiếu R05 | Giữ R05 +200, thêm R10 -200 theo khóa mới |
| 105 | C03 | 31/01/2027 17:03:00 | R05 có thêm tham chiếu chứng từ đảo 72005 | R05 vẫn +200; không cộng thêm bản ảnh của R05 |
| 106 | C04 | 31/01/2027 17:04:00 | Tạo R11, A100/71006, +35 EUR, WHOLESALE, text PAIR-A3 | Thêm R11, không dùng net batch làm khóa |
| 107 | C04 | 31/01/2027 17:04:00 | Tạo R12, B200/72006, -35 EUR, WHOLESALE, text PAIR-B3 | Thêm R12 dù 106+107 có net 0 |
| 108 | C05 | 01/02/2027 08:00:00 | Tạo R13, B200/72007, +15 EUR, RETAIL, text LATE-B, PostingDate 31/01 | Thêm vào kỳ tháng 1 khi công bố phiên mới |

R09–R13 cùng các thành phần khóa chung, ngày hạch toán và đơn vị đã nêu. Dòng mới không có tham chiếu đảo trừ R10. R11/R12 không phải cặp tự động xóa nhau; chúng chỉ được tác giả chọn số đối dấu để thử tính đầy đủ. C05 xảy ra sau khi đã công bố C04, nên không được âm thầm thay bytes của phiên cũ.

Bước sửa không đổi số tiền. Bước tạo bản đảo không xóa hóa đơn gốc. Đây là hai bất biến rất dễ mất nếu chỉ kiểm tra giao diện cuối cùng.

### 3.3. Oracle theo từng mốc

Mọi giá trị trong bảng là trạng thái sau khi áp dụng **đủ** các seq của mốc tương ứng, không phải tổng amount của các bản tin vừa nhận.

| Phiên/mốc | Số khóa | Dương EUR | Âm EUR | Ròng EUR | A100 EUR | B200 EUR | RETAIL / WHOLESALE / PROJECT EUR |
|---|---:|---:|---:|---:|---:|---:|---|
| S0/C0 | 8 | 565 | -55 | 510 | 250 | 260 | 300 / 10 / 200 |
| S1/C01 | 9 | 635 | -55 | 580 | 320 | 260 | 370 / 10 / 200 |
| S2/C02 | 9 | 635 | -55 | 580 | 320 | 260 | 280 / 10 / 290 |
| S3/C03 | 10 | 635 | -255 | 380 | 320 | 60 | 280 / 10 / 90 |
| S4/C04 | 12 | 670 | -290 | 380 | 355 | 25 | 280 / 10 / 90 |
| S4-R, giao lại tới C04 | 12 | 670 | -290 | 380 | 355 | 25 | 280 / 10 / 90 |
| S5/C05 | 13 | 685 | -290 | 395 | 355 | 40 | 295 / 10 / 90 |

Ba điều cần tự tính trước khi đọc kết quả của hệ thống:

- S1 và S2 cùng tiền/count nhưng R02 và R01 khác field. Bỏ bước C02 tạo báo cáo sai dù tổng đúng.
- S3 và S4 cùng ròng và tổng nhóm toàn bộ nhưng sai theo công ty nếu mất R11/R12. Count, khóa và số dương/âm bắt được lỗi mà net không thấy.
- S4 và S4-R giống nhau ở hiện trạng, không bắt buộc giống nhau ở số raw deliveries hoặc số lần thử. Lần giao lại phải được truy vết, nhưng không biến thành giao dịch mới.

Cầu nối ròng của chuỗi chính:

```text
S0 510
+ tạo R09 70                  -> S1 580
+ sửa thuộc tính 0             -> S2 580
+ tạo R10 đảo -200             -> S3 380
+ tạo R11/R12 (+35 -35)         -> S4 380
+ giao nhận lại 0              -> S4-R 380
+ chứng từ ghi nhận muộn +15   -> S5 395
```

Không cộng +90, +150 hoặc +200 của các after-image sửa thuộc tính vào cầu nối ròng. Đó là giá trị của dòng ở trạng thái mới, không phải mức tăng tiền.

### 3.4. Tập dòng chuẩn tại C04

Đây là bảng cần dùng cho đối chiếu field, không chỉ một đáp số 380. `V` là phiên hiện trạng logic của fixture; dòng không đổi giữ 100.

| Khóa rút gọn | EUR | Nhóm | Text hiện tại | Tham chiếu đảo hiện tại | V |
|---|---:|---|---|---|---:|
| A100/71001/010 | 150 | RETAIL | INV-A1-REVIEWED | Không có | 103 |
| A100/71002/010 | 90 | PROJECT | INV-A2 | Không có | 102 |
| A100/71003/010 | -30 | WHOLESALE | CREDIT-A | Không có | 100 |
| A100/71004/010 | 40 | WHOLESALE | ADJUST-A | Không có | 100 |
| B200/72001/010 | 200 | PROJECT | INV-B1 | 72005 | 105 |
| B200/72002/010 | 60 | RETAIL | INV-B2 | Không có | 100 |
| B200/72003/010 | 25 | WHOLESALE | PAIR-B1 | Không có | 100 |
| B200/72004/010 | -25 | WHOLESALE | PAIR-B2 | Không có | 100 |
| A100/71005/010 | 70 | RETAIL | INV-A3 | Không có | 101 |
| B200/72005/010 | -200 | PROJECT | REV-B1 | R05: B200/72001/010 | 104 |
| A100/71006/010 | 35 | WHOLESALE | PAIR-A3 | Không có | 106 |
| B200/72006/010 | -35 | WHOLESALE | PAIR-B3 | Không có | 107 |

Một field tham chiếu về chứng từ đảo ở R05 và field tham chiếu về dòng gốc ở R10 có thể được hiện thực khác nhau tùy nguồn thật. Bảng biểu diễn ý nghĩa cần chứng minh, không ấn định hai field chuẩn SAP phải có cùng cấu trúc với fixture.

### 3.5. Quyết định thiết kế và phản ví dụ

1. **Đích hiện trạng theo khóa, raw theo lần giao.** Cách này cho phép kiểm tra bản tin đã đến mà không cộng nhiều phiên của một dòng. Nếu đưa RunId vào khóa hiện trạng, replay tạo một R02 mới và nhân tiền.
2. **Oracle giữ cả field không đổi tiền.** R02 đổi nhóm 90 EUR và R01 đổi text; tổng/count không bắt được. Nếu yêu cầu thực tế không cần text, có thể giới hạn phạm vi text có phê duyệt, nhưng không tự bỏ một field đã cam kết sau khi thấy nó không cập nhật.
3. **Bản đảo là dòng riêng và dấu chỉ áp một lần.** R05/R10 cùng tồn tại, net PROJECT của B200 bằng 0. Xóa gốc rồi vẫn cộng đảo làm mất 200 EUR lần nữa.
4. **Mỗi phiên công bố gắn một biên và một hợp đồng.** C05 thuộc kỳ tháng 1 nhưng tới sau R1; cần phiên mới và cầu nối +15. Đổi số của R1 mà không đổi phiên phá khả năng tái lập.
5. **Count/khóa, dấu, nhóm và quyền là cổng độc lập.** Cặp R11/R12 không đổi net toàn bộ nhưng chuyển +35 giữa công ty. Không cho phép cổng tổng tiền đạt bù cho cổng tập dòng không đạt.

### 3.6. Hồ sơ nghiệm thu đầu-cuối đã điền bằng quan sát giả lập

Những quan sát sau chỉ minh họa cách ra quyết định. Khi chạy SAP thật, phải thay bằng actual, log và người xác nhận thực; không dùng nhãn PASS ở đây làm bằng chứng runtime.

| Cổng | Given và When | Oracle hoặc quan sát giả lập | Quyết định |
|---|---|---|---|
| G1 — phạm vi hỗ trợ | Chọn đúng nguồn, edition/release, giao diện, consumer, mode và mapping | Bài chỉ có contract EDU, chưa có đối tượng SAP thật | NOT_TESTED hỗ trợ tuyến; không ký production |
| G2 — initial | Nạp S0 vào vùng thử độc lập, đọc bằng U_ALL | 8 khóa; 565/-55/510; A250/B260; field đúng S0 | PASS fixture baseline |
| G3 — tạo và sửa | Từ S0 nhận 101–103, xác định durable applied tới C02 | 9 khóa/580; R02 PROJECT; R01 text mới; nhóm 280/10/290 | PASS nếu đủ cả field; chỉ 580 không đủ |
| G4-bad — thiếu thay đổi | Nhận tới C04 nhưng bỏ 106/107 | 10 khóa/380; A320/B60, khác A355/B25 | FAIL dù net và nhóm toàn bộ khớp |
| G4-R — sửa đường thiếu | Giữ G4-bad, khôi phục 106/107 theo thủ tục được duyệt, không thêm tiền bù | 12 khóa, 670/-290/380; A355/B25; mọi field mục 3.4 khớp | PASS retest fixture cùng C04; giữ quan sát lỗi trước đó |
| G5 — replay | Từ trạng thái đã sửa, giao lại 101–107 và một bản ảnh cũ của R02 ở phiên 100 | Vẫn 12 khóa/380; R02 PROJECT/102, text R01 mới và tham chiếu R05 còn nguyên | PASS giao nhận lại trong EDU-G1, không suy ra mọi trường hợp exactly-once |
| G6 — quyền | U_A/U_B/U_ALL/U_NONE đọc report, chi tiết và export của C04 | Lần lượt 6/355; 6/25; 12/380; từ chối theo contract | PASS fixture quyền chỉ khi mọi đường thử đúng; runtime vẫn chưa thử |
| G7 — công bố | Biên C04 được áp dụng đủ, R1 công bố 31/01 lúc 17:05:30 | R1 giữ C04, từ E101 đến công bố 270 giây, không vượt 300 | PASS phép tính độ mới mẫu; không chứng minh tải cao |
| G8 — đến muộn | Nhận 108 rồi công bố R2 lúc 01/02 08:03:00, mở lại R1 | R2=13 khóa/395, trễ 180 giây; R1 vẫn 12/380 | PASS fixture phiên và cầu nối; không thay R1 bằng R2 |

**Nhánh ngoại lệ bắt buộc:** tạo một ca độc lập từ S3, trong đó payload R11 tới nhưng thiếu `Currency`; R12 đầy đủ. Không được suy EUR từ các dòng lân cận để làm qua cổng. Phần có amount–currency đầy đủ là 11 dòng/345 EUR, còn một dòng R11 lỗi, vì `380 - 35 = 345`. Không công bố 345 là tổng đầy đủ của C04 và không đẩy checkpoint công bố qua phần chưa hợp lệ. Khi nguồn/mapping có thẩm quyền khôi phục đúng EUR và xử lý lại, retest phải về đủ 12 khóa/380 cùng field; giữ cả quan sát lỗi và kết quả sửa.

Sản phẩm bàn giao `DELTA-CHAIN-V1/C04` gồm contract, baseline, bảng thay đổi, oracle từng mốc, mapping, số kiểm soát, diff theo khóa, nhật ký replay và kết quả quyền. Chủ nghiệp vụ xác nhận dấu/phạm vi, người phát triển xác nhận mapping/semantics, người vận hành xác nhận continuity/applied, người kiểm thử xác nhận oracle và actual. Đây là phân công của tình huống, không phải các tên role SAP mặc định.

Hai lượt bổ sung dưới đây **độc lập**, không cộng thành một chuỗi nghiệp vụ mới. Các quan sát vẫn là giả lập, dùng để điền phần retest của cùng hồ sơ:

| Lượt và đầu vào | Thao tác sửa được kiểm chứng | Quan sát bắt buộc và quyết định mẫu |
|---|---|---|
| Q-R, nối ngoại lệ Currency: S3 cùng R11 lỗi và R12 đầy đủ | Giữ payload/quan sát lỗi; xác minh EUR tại nguồn có thẩm quyền, sửa mapping gây thiếu rồi xử lý lại tới C04 | R11 có +35 EUR, R12 có -35 EUR; 12 dòng/12 khóa, 670/-290/380, A355/B25; diff field rỗng. PASS retest fixture, không gán EUR mặc định tại report. |
| P-R, nối gián đoạn: received=107, durable applied=105, chưa công bố S4 | Giữ EDU-G1 và trạng thái đã commit; tiếp tục 106/107 theo thủ tục được tuyến hỗ trợ, sau đó giao lại cùng đoạn | Đích từ 10 khóa/380 qua trạng thái trung gian 11/415 tới 12/380; A355/B25, field mục 3.4 đúng và replay không đổi. PASS bắt kịp C04 của fixture, chưa chứng minh continuity sau C04 hoặc SLA sau phục hồi. |

Phiếu chỉ ký phần đã có actual: phép tính và thiết kế fixture được xác nhận ở đây; hỗ trợ object thật, commit/continuity thực tế, hiệu năng và quyền runtime vẫn **NOT_TESTED**. Nếu P-R chạy sau khi đã vi phạm 300 giây, giữ vi phạm cũ trong hồ sơ và đo độ mới của thay đổi mới sau phục hồi; không dùng việc bắt kịp để đổi lịch sử thành đạt SLA.

## 4. Thực hiện bộ thử trên một tuyến SAP đã xác định

### 4.1. Đi qua cổng hỗ trợ trước cổng số liệu

Một ứng viên chỉ được đưa vào nghiệm thu tích hợp sau khi hồ sơ giải thích được đường nguồn tới đích. Với Datasphere, ghi connection type, object, target và load type; với BW/4HANA, ghi DataSource/delta process, transformation và ADSO liên quan. Với một sản phẩm dữ liệu của SAP Business Data Cloud, ghi contract và cơ chế cập nhật của chính sản phẩm đó, không coi nó tự tương đương với một extractor CDS do dự án tự chọn.

Nếu nguồn chỉ hỗ trợ full, có thể thiết kế một bộ thử full snapshot có kiểm soát và nghiệm thu theo yêu cầu phù hợp. Không đổi tên nó thành CDC để đáp ứng tài liệu. Nếu có delta nhưng không có bằng chứng xóa hoặc thay đổi bảng phân loại, ghi giới hạn rồi thiết kế tuyến bổ sung được hỗ trợ. “Đã preview được” chưa giải quyết các khoảng trống đó.

Trong bài, C02 đổi thuộc tính phân loại và mô tả. Trên một CDS có join, cần kiểm tra đúng thành phần nguồn được theo dõi và mapping phù hợp; một cờ CDC không tự chứng minh mọi thay đổi bảng nối sẽ lan tới report. Tài liệu Analytics Annotations mô tả automatic cho trường hợp đơn giản và mapping của cơ chế CDC; phiên bản và cấu trúc thực tế vẫn là cổng cần kiểm tra.

### 4.2. Tạo biến động bằng cách được phép

Bộ thử phải được chủ dữ liệu chấp thuận và tách môi trường sản xuất. Trên hệ thống thật, dùng hoạt động nghiệp vụ hợp lệ hoặc dữ liệu thử đã chuẩn bị; không sửa bảng nền để ép một sự kiện delta xuất hiện. Với chứng từ đã ghi sổ, chọn sửa trường được ứng dụng cho phép hoặc thay đổi nguồn phân loại riêng. Không thay amount để tái hiện E102, vì E102 của fixture không đổi amount.

Ca xóa vật lý chỉ thực hiện trên bản sao kỹ thuật có semantics xóa được hỗ trợ. Trong **ca D01 độc lập**, clone trạng thái S4 sang đối tượng thử được phép xóa rồi xóa khóa R04. Oracle clone là 11 khóa/340 EUR, A315/B25, nhóm 280/-30/90. Không chạy ca ấy trên bút toán đã hạch toán và không dùng kết quả D01 để xóa hóa đơn gốc của một bản đảo.

Giữ riêng bằng chứng “nguồn đã đổi” và “delta đã chuyển đúng”. Nếu operator tưởng đã sửa nguồn nhưng thực tế hoạt động chưa commit hoặc sửa nhầm hệ/client, việc đích không đổi chưa đủ kết luận lỗi CDC.

### 4.3. Đối chiếu raw trước khi diễn giải tiền

Với mỗi thay đổi, xác định:

1. Đã có đúng dữ kiện ở nguồn theo khóa đầy đủ chưa?
2. Tuyến hứa gửi full after-image, chênh lệch cộng dồn hay một cặp bản ảnh?
3. Có field operation/record mode do nguồn cung cấp không, và phiên mapping diễn giải nó thế nào?
4. Một trạng thái có thể được gửi nhiều lần hoặc chỉ trạng thái cuối tới một biên không?
5. Ở đích, dữ liệu đang được đọc là raw log, staging, current hay report?

Với fixture hiện trạng, không yêu cầu mỗi event logic phải tương ứng đúng một message vật lý trong mọi sản phẩm. Nếu nguồn gộp nhiều thay đổi thành bản ảnh cuối được hỗ trợ, kiểm chứng cuối mốc vẫn có thể đạt. Nếu yêu cầu là lịch sử từng lần sửa, đó là sản phẩm khác: cần contract đảm bảo lịch sử, không suy từ một bảng hiện trạng đúng.

Ở BW/4HANA, nguồn after-image và nguồn additive không được xử lý lẫn nhau; thứ tự bản ảnh cùng khóa cũng quan trọng để bản cũ không ghi đè bản mới. Các bản tin 101–108 trong bài là lớp logic đã diễn giải, không phải hướng dẫn tự thay 0RECORDMODE của một DataSource thật.

### 4.4. Received, applied và published có thể khác nhau

Giả sử monitor cho biết tầng nhận đã đọc tới 107, nhưng transaction đích mới áp dụng bền vững đến 105. Report vẫn tương ứng S3: 10 khóa/380. Việc net 380 cũng là net S4 không cho phép ghi “đã bắt kịp C04”.

Cần giữ ba bằng chứng:

```text
Received evidence: đã nhận đoạn thay đổi tới biên nào, trong generation nào
Applied evidence: đã commit đúng và đầy đủ trạng thái nào tại đích
Publication evidence: phiên nào được mở cho ai từ trạng thái đã kiểm chứng
```

Nếu 106 và 107 tới riêng lẻ, trạng thái giữa chừng sau 106 là 11 khóa/415 EUR, A355/B60; đó không phải S4. Contract của bài chỉ công bố sau khi đủ mốc C04 và các cổng chất lượng đạt. Một hệ thống không có cơ chế đồng bộ nhiều đối tượng tự động phải được thiết kế cổng công bố phù hợp; không gán khả năng atomic cho công cụ chỉ vì bảng oracle có một hàng.

Trong SAP Datasphere, cấu hình delta theo interval và theo scheduled time có hành vi chạy khác nhau. Không coi mọi trạng thái Active là lỗi job chưa xong, cũng không coi một lần scheduled hoàn tất là đã chứng minh nguồn không còn thay đổi. Lưu run settings cùng bằng chứng của lần thử. Monitor và object details giúp nối run/messages/metrics, nhưng kết luận số liệu còn cần đọc đúng sản phẩm đích.

### 4.5. Gián đoạn và khả năng đọc lại

Một phép thử phục hồi hữu ích cho chuỗi này:

- Baseline và mapping không đổi, nguồn đã tới C04.
- Tầng nhận có bằng chứng tới 107, applied chỉ tới 105.
- Gián đoạn xảy ra trước khi công bố S4; giữ phiên đã công bố trước đó và trạng thái cũ rõ ràng.
- Theo quy trình được nguồn–consumer hỗ trợ, tiếp tục phần còn thiếu hoặc giao lại đoạn cần thiết.
- Sau phục hồi, phải có đủ R11/R12, R02 PROJECT, text R01 mới, R05/R10 nguyên vẹn và 12 khóa/380.
- Giao lại lần nữa không đổi hiện trạng; đo độ mới sau phục hồi, không xóa lịch sử vi phạm.

Pause/resume không mặc định tương đương stop/restart. Tài liệu SAP phân biệt các hành động này; việc tiếp tục còn phụ thuộc trạng thái nguồn và dữ liệu thay đổi còn được bảo toàn. Với delta chạy `At Scheduled Time`, tài liệu hiện hành phân biệt stop có/không clean up; `Restart Object` bắt đầu lại từ đầu và không được hỗ trợ cho cấu hình scheduled này. Vì vậy hồ sơ phải ghi action, run setting và khả năng giữ runtime state thực tế, không dùng chữ “restart” thay cho mọi kiểu tiếp tục. Nếu đoạn cần đọc lại đã mất hoặc generation không khớp, không tự nâng checkpoint hay lùi timestamp để giả có continuity. Ghi BLOCKED, chọn phương án khởi tạo/đối chiếu lại được duyệt và giữ đường liên hệ giữa thế hệ cũ với thế hệ mới.

Cũng không lấy một bản snapshot hiện tại bất kỳ để so với C04. Khi nguồn đã có R13 của C05, tổng 395 không phủ định oracle 380 của C04. Phải căn chỉnh cùng biên hoặc dùng bản chứng cứ bất biến đã giữ.

## 5. Kiểm tra bằng khóa, field, số kiểm soát và quyền

### 5.1. Thứ tự đọc kết quả giúp tránh sửa nhầm

Kiểm tra theo thứ tự: contract/phiên → tập khóa và trùng → field bắt buộc → amount/currency/dấu → nhóm → quyền/đường tiêu thụ → độ mới. Nếu tập khóa đã sai, không bắt đầu bằng chỉnh công thức tổng. Nếu cùng khóa nhưng text cũ, không đổi bộ lọc để che dòng đó.

Tại C04, kiểm soát tối thiểu gồm:

- 12 dòng vật lý và 12 khóa đầy đủ phân biệt trong current.
- Tập thiếu/thừa rỗng so với mục 3.4.
- Từng amount–currency và field đã cam kết đúng.
- 8 dòng dương, 4 dòng âm, không có amount null, tổng 670/-290/380 EUR.
- Công ty A100/B200 là 355/25; nhóm toàn bộ 280/10/90.
- B200/PROJECT có hai dòng +200/-200, không phải kết quả không có dữ liệu.
- Phát lại giữ nguyên các kiểm soát trên, không chỉ giữ net.

Một checksum của artifact giúp chứng minh tệp đối chiếu không bị đổi sau khi lưu, nhưng không tự chứng minh dữ liệu nghiệp vụ đúng. Chỉ hash đúng file sai vẫn sai; người tính oracle phải độc lập với cách hiện thực đang được kiểm thử.

### 5.2. Truy vấn số kiểm soát chỉ đọc

Các tên `EDU_ACTUAL_C04` và `EDU_EXPECTED_C04` dưới đây là bảng dữ liệu thử do người triển khai chuẩn bị theo contract, **không phải bảng SAP chuẩn**. Chỉ chạy SELECT trên môi trường được phép. Bảng actual phải là ảnh cùng biên C04, không phải current đang thay đổi hoặc raw log.

```sql
SELECT CompanyCode, Currency,
       COUNT(*) AS PhysicalRows,
       SUM(CASE WHEN SignedValue > 0 THEN 1 ELSE 0 END) AS PositiveRows,
       SUM(CASE WHEN SignedValue < 0 THEN 1 ELSE 0 END) AS NegativeRows,
       SUM(CASE WHEN SignedValue IS NULL THEN 1 ELSE 0 END) AS NullAmountRows,
       SUM(CASE WHEN SignedValue > 0 THEN SignedValue ELSE 0 END) AS PositiveValue,
       SUM(CASE WHEN SignedValue < 0 THEN SignedValue ELSE 0 END) AS NegativeValue,
       SUM(SignedValue) AS NetValue
FROM EDU_ACTUAL_C04
GROUP BY CompanyCode, Currency;
```

Kỳ vọng A100 có 6 dòng, 5 dương/1 âm, 385/-30/355 EUR; B200 có 6 dòng, 3 dương/3 âm, 285/-260/25 EUR. `SUM` có thể bỏ qua null; vì vậy phải đọc cả cột null và số dòng nguồn cần có. Không coi phần tổng còn tính được là tổng đầy đủ khi một field tiền bị thiếu.

Kiểm tra trùng theo **bộ khóa**, không nối chuỗi bằng dấu phân cách tùy ý:

```sql
SELECT SourceSystem, Client, Ledger, CompanyCode,
       FiscalYear, DocumentNo, LineNo, COUNT(*) AS Copies
FROM EDU_ACTUAL_C04
GROUP BY SourceSystem, Client, Ledger, CompanyCode,
         FiscalYear, DocumentNo, LineNo
HAVING COUNT(*) <> 1;
```

Không có dòng trả về chỉ chứng minh không trùng theo khóa ở bảng actual. Nó không chứng minh không thiếu R11/R12, cũng không chứng minh khóa được chọn đã đủ hạt nghiệp vụ.

### 5.3. Diff từng field sau khi đã loại trùng

Bảng expected phải được dựng từ fixture độc lập, không sao chép từ kết quả pipeline. Cả hai phía không có khóa null và không trùng trước khi join.

Trong hai bảng thử, `V` là phiên logic ở mục 3.4 và `ReferenceDocument` là cột tham chiếu tùy chọn đã chuẩn hóa về cùng quy ước ở cả hai phía. Các ô “Không có” trong bảng trình bày được lưu bằng SQL `NULL`, không phải chuỗi chữ ấy. Mapping tham chiếu của R05/R10 cần giữ đủ ý nghĩa từ nguồn trước khi so; không ép mọi trường SAP thật có cấu trúc giống nhau.

```sql
SELECT E.SourceSystem AS ExpectedSourceSystem,
       A.SourceSystem AS ActualSourceSystem,
       E.Client AS ExpectedClient, A.Client AS ActualClient,
       E.Ledger AS ExpectedLedger, A.Ledger AS ActualLedger,
       E.FiscalYear AS ExpectedFiscalYear, A.FiscalYear AS ActualFiscalYear,
       E.CompanyCode AS ExpectedCompany,
       A.CompanyCode AS ActualCompany,
       E.DocumentNo AS ExpectedDocument,
       A.DocumentNo AS ActualDocument,
       E.LineNo AS ExpectedLine,
       A.LineNo AS ActualLine,
       E.SignedValue AS ExpectedValue,
       A.SignedValue AS ActualValue,
       E.ReviewGroup AS ExpectedGroup,
       A.ReviewGroup AS ActualGroup,
       E.DocText AS ExpectedText,
       A.DocText AS ActualText,
       E.Currency AS ExpectedCurrency, A.Currency AS ActualCurrency,
       E.ReferenceDocument AS ExpectedReference,
       A.ReferenceDocument AS ActualReference,
       E.V AS ExpectedVersion, A.V AS ActualVersion
FROM EDU_EXPECTED_C04 E
FULL OUTER JOIN EDU_ACTUAL_C04 A
  ON E.SourceSystem = A.SourceSystem
 AND E.Client = A.Client
 AND E.Ledger = A.Ledger
 AND E.CompanyCode = A.CompanyCode
 AND E.FiscalYear = A.FiscalYear
 AND E.DocumentNo = A.DocumentNo
 AND E.LineNo = A.LineNo
WHERE E.DocumentNo IS NULL OR A.DocumentNo IS NULL
   OR E.SignedValue <> A.SignedValue
   OR A.SignedValue IS NULL
   OR E.Currency <> A.Currency OR A.Currency IS NULL
   OR E.ReviewGroup <> A.ReviewGroup OR A.ReviewGroup IS NULL
   OR E.DocText <> A.DocText OR A.DocText IS NULL
   OR E.V <> A.V OR A.V IS NULL
   OR E.ReferenceDocument <> A.ReferenceDocument
   OR (E.ReferenceDocument IS NULL AND A.ReferenceDocument IS NOT NULL)
   OR (E.ReferenceDocument IS NOT NULL AND A.ReferenceDocument IS NULL);
```

Trong fixture này amount, currency, group, text và phiên đều bắt buộc, nên điều kiện trên bắt null ở actual. Với tham chiếu đảo tùy chọn, query so cả giá trị khác nhau lẫn “một phía null, phía kia có giá trị”; không COALESCE về một sentinel có thể trùng dữ liệu thật. Hai phía cùng null là khớp cho field tùy chọn. Các cột khóa hai phía được xuất riêng để truy được dòng thiếu/thừa mà không làm mất định danh hệ/client/ledger/năm. Query chỉ xác minh các field đã liệt kê; thêm date role hoặc field khác nếu contract thật yêu cầu, không suy rằng diff rỗng đã chứng nhận mọi cột nguồn.

Nếu diff còn hai dòng amount -10/+10, tổng delta bằng 0 vẫn là hai lỗi. Nếu diff có R02 sai nhóm, tổng theo công ty vẫn có thể đúng. Sửa ở tầng mapping/nguồn/áp dụng gây lỗi, rồi chạy lại đúng baseline; không sửa kết quả expected để làm bảng diff rỗng.

### 5.4. Quyền là một phần của oracle

Tại C04:

| Danh tính logic | Phạm vi được duyệt | Dòng/khóa kỳ vọng | Ròng EUR | Điều cần bắt |
|---|---|---:|---:|---|
| U_A | A100 | 6 | 355 | Không có khóa hay subtotal B200 |
| U_B | B200 | 6 | 25 | R05/R10 đều có, cặp đảo không bị giấu vì net 0 |
| U_ALL | A100 và B200 | 12 | 380 | Không dùng kết quả này ký thay U_A/U_B |
| U_NONE | Không được đọc sản phẩm | Từ chối theo contract | Không trả tổng | Không biến deny thành số 0 hợp lệ |

U_B lọc PROJECT thấy hai dòng +200 và -200, tổng 0. Điều đó khác U_NONE bị từ chối, khác một phạm vi hợp lệ không có dòng, và khác nguồn đang lỗi. Giao diện cần biểu diễn đúng trạng thái, không thay tất cả bằng “0 EUR”.

Thử cùng người dùng qua report, drill-down, export và đường tiêu thụ đã được phê duyệt trong môi trường thử. Không thử vượt quyền bằng credential của người khác. Data access control ở Datasphere là cơ chế bảo vệ theo dòng cho đối tượng phù hợp; một tài khoản thu nhận rộng quyền không tự làm bản sao/report an toàn cho mọi người. Hồ sơ actual chỉ chia sẻ khóa và nội dung cho vai trò được phép xem, không đính kèm secret.

Phạm vi thực thi bảo vệ cũng phải được ghi: tài liệu DAC phân biệt đối tượng còn trong modeling space với tiêu thụ qua space khác hoặc SAC; không lấy preview của người có quyền mô hình hóa làm bằng chứng người xem báo cáo đã bị giới hạn. Ca U_A/U_B cần đi qua đúng đường tiêu thụ dự kiến, đồng thời quyền truy cập raw/modeling được rà riêng theo vai trò, không mở rộng quyền để làm phép thử qua.

### 5.5. Ma trận ca độc lập ngoài chuỗi chuẩn

Mỗi ca dưới đây bắt đầu lại từ trạng thái được nêu. Không cộng số lỗi của nhiều ca để giải thích một run khác.

| Mã | Baseline và thay đổi có chủ đích | Kết quả cần phát hiện hoặc kỳ vọng |
|---|---|---|
| T01 | Initial S0 | 8 khóa/510; field, dấu, công ty và nhóm khớp |
| T02 | S0 + tạo R09 | 9 khóa/580; không đổi tám khóa cũ |
| T03 | S1 + sửa R02/R01 | Net/count giữ 580/9, nhưng nhóm và text phải đổi |
| T04 | S2 + bản đảo R10 và tham chiếu R05 | 10 khóa/380; giữ cả gốc/đảo và tham chiếu |
| T05 | S3 + R11/R12 | 12 khóa/380; A355/B25 thay A320/B60 |
| T06 | S4 nhưng thiếu R11/R12 | 10 khóa/380, A320/B60: FAIL tập và phạm vi |
| T07 | S4 nhưng R02 vẫn RETAIL | 12 khóa/380; nhóm 370/10/0 thay 280/10/90: FAIL thuộc tính |
| T08 | S4 nhưng R01 text cũ | Các tổng không đổi; diff text phải FAIL |
| T09 | S0 rồi append mọi after-image 101–107 như tiền mới | 15 dòng vật lý/12 khóa, net 820 EUR: FAIL semantics |
| T10 | S4 rồi append nguyên snapshot S4 lần nữa | 24 dòng/12 khóa, net 760: FAIL replay hiện trạng |
| T11 | S4 rồi bản ảnh R02 phiên 100 tới sau | Không đưa R02 về RETAIL; cùng generation và thứ tự có căn cứ |
| T12 | Cùng generation/khóa/phiên R02 nhưng hai payload khác nhau | Chặn xung đột, không chọn theo giờ nhận để ký |
| T13 | S4 nhưng loại mọi số âm | 8 dòng, 670 EUR: FAIL cả dấu và tập |
| T14 | S4 nhưng bỏ R05 do đã đảo, vẫn giữ R10 | 11 khóa/180 EUR: FAIL định nghĩa phát sinh |
| T15 | S4 nhưng nhân dấu R10 lần nữa thành +200 | 12 khóa/780 EUR; dòng R10 sai +400 |
| T16 | Nhận tới 107 nhưng applied mới 105 | Chưa đạt C04; 10 khóa/380 không được ký là S4 |
| T17 | S3 + R11 thiếu Currency, R12 đầy đủ | 1 lỗi; phần hợp lệ 345 EUR không được công bố là tổng C04 |
| T18 | Clone kỹ thuật S4 được phép xóa R04 | 11 khóa/340; không coi xóa kỹ thuật là bản đảo FI |
| T19 | S4, thêm R13 tới C05 và mở lại phiên R1 | R2 13/395; R1 vẫn 12/380, bridge +15 |
| T20 | U_A/U_B/U_ALL/U_NONE tại C04 | 6/355, 6/25, 12/380, deny; kiểm cả export và chi tiết |

Các ca kỹ thuật cần môi trường đủ an toàn để cố tình gây lỗi. Nếu không có quyền tạo lỗi, có thể chuẩn bị bản sao kết quả sai và dùng bộ đối chiếu phát hiện, đồng thời ghi rõ chưa thử cơ chế gây lỗi/phục hồi runtime. Không giả quan sát trên hệ thật từ một phép tính offline.

## 6. Kết luận nghiệm thu phải có ranh giới và retest

### 6.1. Đừng ký bằng một chữ PASS

Một biên bản có ích giữ ít nhất các thành phần sau:

```text
Package: DELTA-CHAIN-V1 / EDU-G1 / C04
Phạm vi: hiện trạng tháng 01, EUR, A100+B200
Chuỗi: S0 rồi 101–107, cùng version mapping được nêu trong hồ sơ chạy
Expected current: 12 dòng/12 khóa, dương 670, âm -290, net 380
Expected company: A100=355, B200=25
Expected group: RETAIL=280, WHOLESALE=10, PROJECT=90
Field bắt buộc: khóa, amount–currency, group, text, quan hệ đảo đã cam kết
Replay: hiện trạng không đổi; raw giữ lịch sử giao nhận riêng
Công bố mẫu: R1/C04, 31/01/2027 17:05:30 +07:00
Quyết định trong bài: PASS phép tính/thiết kế fixture, không phải SAP runtime
Phần chưa thử: hỗ trợ object thật, mapping thật, continuity và SLA tải cao
```

Khi chạy tích hợp, lưu thêm source/target/connection/object/version, run/request và đường dẫn bằng chứng được phép chia sẻ. Không điền token thực tế giả để làm phiếu trông hoàn chỉnh. Một phần không áp dụng phải ghi lý do; phần chưa thử ghi NOT_TESTED, không bỏ trống rồi ngầm hiểu là đạt.

### 6.2. Trạng thái kết luận và hành động

- **PASS:** actual đạt oracle và các điều kiện đã định cho đúng ca, đúng phạm vi. PASS phép tính fixture khác PASS runtime.
- **FAIL:** đã có actual trái điều kiện; giữ bằng chứng, tác động và cách sửa dự kiến. Không thu nhỏ expected sau khi thấy lỗi.
- **BLOCKED:** chưa chạy hoặc chưa kết luận được do thiếu điều kiện bắt buộc, như mất dữ liệu thay đổi cần đọc lại. Một lỗi mạng không chứng minh ca deny quyền đạt.
- **NOT_TESTED:** chưa có quan sát cho yêu cầu. Ví dụ replay một batch thành công chưa chứng minh tất cả kiểu crash, schema change hoặc lịch sử mọi lần sửa.

Nếu thiếu R11/R12 nhưng net 380, phải FAIL tính đầy đủ, không dùng PASS tiền để kết luận chung PASS. Nếu đạt C04 sau phục hồi nhưng đã trễ giới hạn trước đó, có thể đóng phần sai dữ liệu sau retest nhưng giữ vi phạm độ mới và đo lại. Hai việc không phủ định nhau.

### 6.3. Retest nối với lỗi, không xóa lỗi

Một retest cần ghi baseline, bản sửa, thao tác và oracle. Ví dụ G4-R sửa đường thu nhận/áp dụng 106–107, giữ C04 và contract gốc, rồi chứng minh đủ 12 khóa. Không “sửa” bằng nhập thêm +35/-35 ở report chỉ để count đúng; phải chứng minh thay đổi đi qua đường dự kiến.

Với R11 thiếu Currency, người có thẩm quyền xác nhận đơn vị ở nguồn/mapping và tạo lượt xử lý lại có dấu vết. Với R02 còn nhóm cũ, thử lại đúng thay đổi nguồn phân loại, không đổi amount ở fact để ép CDC chạy. Với ảnh cũ tới muộn, kiểm cả field và version, không chỉ net sau replay.

Sau cùng, giữ phiên report đã công bố và tạo phiên ứng viên mới. Chỉ chuyển khi tất cả cổng bắt buộc đạt và người có trách nhiệm chấp nhận phạm vi. Không có quyền tự mở rộng role, thay công thức tài chính hoặc sửa dữ liệu gốc để làm bộ thử qua.

## Lỗi thường gặp và cách sửa

| Sai cách làm | Hệ quả hoặc dấu hiệu | Cách sửa có thể kiểm chứng |
|---|---|---|
| Chỉ thử tạo mới | Không thấy after-image sửa bị cộng tiền | Thêm C02 và kiểm R02/R01 cùng count/net không đổi |
| Lấy amount bản tin làm delta cộng dồn | Bản ảnh của dòng cũ bị cộng lại; T09 lên 820 | Đọc semantics, áp current hoặc thiết kế additive riêng; retest từng mốc |
| Chỉ so ròng 380 | Mất R11/R12 vẫn qua | So khóa, count, dương/âm và công ty 355/25 |
| Bỏ field không đổi tiền khỏi oracle | R02 nhóm cũ, R01 text cũ không bị phát hiện | Giữ field đã cam kết và diff theo khóa |
| Loại dòng âm | Mất credit và bản đảo, số lên 670 | Giữ dấu từ measure nguồn; so 4 dòng âm/-290 |
| Xóa hóa đơn gốc rồi cộng bản đảo | R05 mất thêm 200, net còn 180 | Chốt định nghĩa phát sinh, giữ cả hai khóa và tham chiếu |
| Nhân dấu lần hai | R10 thành +200, net 780 | Chuẩn hóa dấu đúng một lần; đối chiếu amount gốc mỗi khóa |
| Dùng RunId trong khóa current | Giao lại thành nhiều chứng từ | Tách delivery key và business key; replay phải giữ 12 khóa |
| Dùng giờ nhận để chọn bản mới nhất | Ảnh cũ ghi đè R02 đã đổi nhóm | Dùng thứ tự có thẩm quyền trong generation; chặn xung đột |
| Đồng nhất received với applied | Tới 107 trên monitor nhưng đích mới S3 | Giữ bằng chứng commit và cổng công bố; retest phần 106/107 |
| SUM bỏ null mà không đếm lỗi | Thiếu currency/amount vẫn hiện một tổng | Cổng chất lượng trước publish, giữ khóa lỗi, không tự lấp |
| Ký quyền bằng tài khoản rộng | U_A có thể lộ khóa B200 qua export | Thử đúng từng danh tính trên các đường được duyệt |
| So hiện tại C05 với expected C04 | Kết luận nhầm +15 là lỗi pipeline | Căn chỉnh biên/phiên, giữ R1 và bridge R2 |
| Stop/restart để làm mất dấu lỗi | Không biết continuity hay generation | Theo thủ tục phục hồi được hỗ trợ, giữ bằng chứng cũ và cổng khởi tạo lại |

## Bài thực hành

Các bài độc lập trừ khi nêu rõ dùng chuỗi ở mục 3. Đơn vị EUR, số thập phân chính xác, không đổi tiền tệ hoặc thuế. Hãy tự tính trước khi mở đáp án.

### Bài 1 — Hoàn thành oracle chuỗi

Từ S0 8 khóa/510 EUR, thực hiện lần lượt 101–107. Tính count, ròng và nhóm ở S2, rồi count, tổng dương/âm và công ty tại S4. Giải thích tại sao amount +90 của sự kiện sửa R02 không được cộng như một giao dịch mới. Nêu ít nhất hai kiểm soát ngoài net để xác nhận bước tạo R11/R12.

### Bài 2 — Cùng 380 nhưng khác dữ liệu

Đích A tại C04 giữ đúng S3, thiếu riêng R11/R12. Đích B đủ 12 khóa và mọi amount đúng nhưng R02 vẫn RETAIL. Đích C đủ khóa, amount, group đúng nhưng R01 còn text INV-A1. Tính count/công ty của A và nhóm toàn bộ của B. Ca nào đạt nếu contract yêu cầu đầy đủ các field mục 3.4? Viết một điều kiện Given–When–Then bắt được A mà không dựa riêng net.

### Bài 3 — After-image và replay

Một hiện thực bắt đầu từ S0 rồi append mỗi after-image 101–107 thành dòng tiền riêng. Một hiện thực khác đã có S4 đúng nhưng append nguyên S4 thêm lần nữa. Tính số dòng vật lý, khóa phân biệt và net của từng ca. Một người đề xuất SUM(DISTINCT SignedValue) để chữa trùng: giải thích vì sao không phải cách sửa đúng theo contract và nêu kiểm tra cần giữ khi giao lại.

### Bài 4 — Bản đảo và xóa kỹ thuật

Từ S4 đúng, ca A loại riêng R05 vì đã có bản đảo nhưng vẫn giữ R10. Ca B đổi dấu R10 từ -200 thành +200. Ca D là clone kỹ thuật được phép xóa R04; không thay đổi các dòng khác. Tính net/count của mỗi ca và chỉ rõ ca nào có thể là oracle hợp lệ cho hành vi đã nêu. Trong D, nếu ảnh R04 cũ được giao lại sau delete, điều kiện bảo vệ nào cần được kiểm chứng thay vì mặc định upsert mọi bản tin?

### Bài 5 — Applied chưa tới biên và thiếu Currency

Ca P: tầng nhận đã đọc 107, applied bền vững mới 105. Tại 17:10, thay đổi sớm nhất chưa áp dụng là 106 commit 17:04. Tính tuổi tồn đọng, cho biết có được công bố C04 không và mô tả retest sau tiếp tục. Ca Q độc lập: R11 thiếu Currency, R12 đầy đủ và các dòng S3 đầy đủ. Tính số dòng hợp lệ/phần tổng có thể tính; có được dùng EUR mặc định để ký C04 không?

### Bài 6 — Quyền và phiên đến muộn

R1 đóng băng C04, R2 nhận thêm R13 theo C05. Tính số dòng/net cho U_A, U_B và U_ALL ở R2; nêu kết quả khi mở lại R1. Người dùng U_B lọc PROJECT ở R1 thấy 0 EUR: cần bao nhiêu dòng và vì sao không được hiển thị giống U_NONE? Với R13 commit 08:00 và R2 publish 08:03, tính độ trễ; phát biểu một kết luận có phạm vi thay vì “toàn hệ thống đã đạt exactly-once”.

## Gợi ý đáp án và cách tự đối chiếu

<details>
<summary>Mở gợi ý cho sáu bài thực hành</summary>

**Bài 1.** S2 có 9 khóa/580 EUR, nhóm RETAIL280/WHOLESALE10/PROJECT290. R02 +90 đã tồn tại trong S0/S1; thay nhóm chỉ chuyển 90 từ RETAIL sang PROJECT, không tăng tiền. S4 có 12 khóa, dương670/âm-290/ròng380, A355/B25. So tập khóa R11/R12, count12, dương/âm hoặc subtotal công ty sẽ bắt được cặp mới; chỉ net và nhóm toàn bộ không đủ vì +35/-35 cùng WHOLESALE triệt tiêu.

**Bài 2.** A có 10 khóa/380, A320/B60; sai dù net đúng. B có 12/380 nhưng nhóm 370/10/0 vì chưa chuyển R02 90 sang PROJECT. C sai text. Không ca nào đạt đầy đủ contract field. GWT mẫu: Given C04 phải chứa đủ 12 khóa, When đọc current/export cùng biên bằng U_ALL, Then thiếu/thừa rỗng, A100=355/B200=25 và R11=+35/R12=-35; nếu chỉ có 10 khóa thì FAIL dù net380.

**Bài 3.** Ca append after-image: 8 dòng S0 + 7 lần giao=15 dòng vật lý, 12 khóa phân biệt; net `510+70+90+150-200+200+35-35=820`. Ca append full S4: 24 dòng/12 khóa, net760. SUM(DISTINCT amount) không nhận diện chứng từ; nó có thể gộp hai dòng hợp lệ cùng giá trị trong dữ liệu khác, cũng không sửa group/text hay ảnh cũ. Sửa mapping/semantics theo nguồn và sản phẩm current; replay phải giữ đúng 12 dòng/12 khóa, từng amount/currency/field/version và nhóm, raw deliveries được ghi riêng.

**Bài 4.** A: 11 khóa/180, không đạt định nghĩa phát sinh vì đã bỏ R05 +200 trong khi vẫn tính đảo. B: 12 khóa/780, R10 sai +400. D: 11 khóa/340, A315/B25, nhóm 280/-30/90; đúng cho clone kỹ thuật theo ca D, không phải oracle S4 của nguồn chứng từ gốc. Phải chứng minh thứ tự delete và ảnh cũ trong cùng generation, trạng thái xóa/điểm đã xử lý được giữ đủ để ảnh cũ không hồi sinh khóa. Nếu tuyến không bảo đảm được, chặn và chọn thủ tục được duyệt; không tự suy từ thời gian nhận.

**Bài 5.** P: 17:10−17:04=360 giây, vượt 300; chưa được công bố C04 dù net hiện tại380. Retest giữ EDU-G1/S0 và applied105, tiếp tục/giao lại đúng đoạn theo cơ chế hỗ trợ, đạt 12 khóa/380, A355/B25, field mục3.4 và replay không đổi; kiểm tiếp continuity/độ mới sau phục hồi. Q: 11 dòng có amount–currency đầy đủ, 1 lỗi; phần hợp lệ345 EUR vì thiếu phần +35 của R11. Không công bố345 là tổng đầy đủ, không tự gán EUR; xác minh nguồn/mapping có thẩm quyền rồi xử lý lại đủ12/380 và giữ dấu vết cũ/mới.

**Bài 6.** R2: U_A 6 dòng/355, U_B 7 dòng/40, U_ALL13/395. R1 vẫn U_A6/355, U_B6/25, U_ALL12/380. U_B/PROJECT ở R1 có hai dòng R05+200/R10-200, net0; khác deny của U_NONE và khác tập hợp hợp lệ rỗng. R13 trễ180 giây, đạt giới hạn mẫu300 cho ca này. Kết luận mẫu: fixture C04/C05 và các lần giao lại đã thử giữ đúng hiện trạng, quyền và phiên theo contract; chưa chứng nhận mọi kiểu gián đoạn, mọi nguồn hoặc exactly-once toàn hệ thống.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một lần sửa text phải có mặt trong bộ nghiệm thu delta dù KPI tiền không đổi?
2. Một dòng -200 trong payload có đủ để xác định là delete hoặc reverse image kỹ thuật không?
3. Có 12 khóa phân biệt thì đã chứng minh không nhân tiền chưa?
4. Received=107 nhưng applied=105, hai tổng đều380; có thể công bố C04 không?
5. Có cần raw chỉ chứa một lần giao mỗi chứng từ để current không trùng không?
6. Vì sao sửa amount FI để kích CDC là một phép thử sai cho tình huống C02?
7. Một request replay đạt có chứng minh đã lưu lịch sử mọi thay đổi trung gian không?
8. Kết quả 0 EUR của hai dòng bù trừ khác gì với lỗi quyền và với tổng tính trên dữ liệu thiếu?

<details>
<summary>Mở gợi ý trả lời tự kiểm tra</summary>

1. Contract đã cam kết field ấy; nếu chỉ kiểm amount, pipeline có thể mất cập nhật không đổi tiền. R01 minh họa cùng count, net, nhóm nhưng text sai.
2. Không. Phải đọc loại bản tin và hợp đồng nguồn. R10 là dòng đảo nghiệp vụ đang tồn tại, có khóa riêng; dấu amount không thay operation/record mode.
3. Chưa. Có thể 15 dòng vật lý nhưng12 khóa, hoặc12 dòng nhưng amount/field sai theo khóa. Cần count vật lý, trùng theo khóa và diff từng field.
4. Không. Thiếu106/107 cho thấy chưa đủ tập C04; net bằng nhau chỉ do cặp triệt tiêu. Giữ cổng công bố tới khi có bằng chứng applied và oracle đầy đủ.
5. Không. Raw có thể giữ nhiều deliveries để truy vết; current phải diễn giải đúng và chỉ có trạng thái theo khóa. Không SUM toàn raw như tiền nghiệp vụ.
6. C02 chỉ đổi thuộc tính/mô tả; đổi tiền là thay nghiệp vụ và có thể trái giới hạn chứng từ đã hạch toán. Nó còn che việc thay bảng phân loại không được bắt đúng; thử đúng loại thay đổi đã cam kết.
7. Không. Bảng current có thể đúng dù nguồn chỉ chuyển bản ảnh cuối. Lịch sử từng thay đổi cần một contract và bằng chứng riêng.
8. Hai dòng bù trừ có tập khóa và giá trị hợp lệ; deny phải không lộ dữ liệu; dữ liệu thiếu phải giữ lỗi và chưa chứng nhận tổng đầy đủ. Không đồng nhất ba trạng thái bằng một số0.

</details>

## Checklist nghiệm thu chuỗi delta

- [ ] Tuyến nguồn–edition/release–interface–consumer–mode có bằng chứng hoặc ghi rõ chưa thử.
- [ ] Contract chốt measure, dấu, kỳ, currency, khóa, thuộc tính và phạm vi quyền.
- [ ] Baseline và generation được nhận diện, không ghép tùy ý hai initial/delta khác nhau.
- [ ] Tính oracle từng mốc độc lập, không cộng after-image như chênh lệch tiền.
- [ ] C02 kiểm được group/text thay đổi dù net/count giữ nguyên.
- [ ] Gốc và bản đảo còn đúng hai khóa, dấu chỉ áp một lần.
- [ ] Cặp triệt tiêu được kiểm bằng tập khóa, dấu và subtotal công ty.
- [ ] Current không trùng theo bộ khóa đầy đủ; raw log được đọc đúng vai trò.
- [ ] Diff amount–currency, group, text và tham chiếu đã cam kết rỗng.
- [ ] Replay, ảnh cũ và xung đột cùng phiên có kết quả mong đợi cụ thể.
- [ ] Received, durable applied và phiên công bố có bằng chứng riêng.
- [ ] Thiếu field/đứt đoạn chặn công bố, không tự nâng checkpoint hoặc lấp dữ liệu.
- [ ] Phục hồi giữ lỗi cũ, bản sửa, retest và giới hạn sau biên đã thử.
- [ ] Độ mới đo từ mốc đã chốt; bắt kịp không xóa vi phạm trước đó.
- [ ] Quyền được thử theo đúng người xem trên report, chi tiết và export được duyệt.
- [ ] Phiên R1 còn tái lập được sau R2; dữ liệu đến muộn có bridge theo khóa.
- [ ] PASS fixture, PASS runtime, FAIL, BLOCKED và NOT_TESTED không bị dùng lẫn.
- [ ] Người ký xác nhận phạm vi đã quan sát, không suy ra mọi nguồn hoặc exactly-once.

## Tài liệu tham khảo

Các tài liệu dưới đây được dùng để đối chiếu khả năng và ngữ nghĩa sản phẩm; fixture, số liệu, mã cổng và quy trình nghiệm thu trong bài là thiết kế học tập riêng. Chọn đúng edition/release và kiểm lại tài liệu áp dụng trước khi triển khai. Không có trang tham khảo nào tự chứng nhận object hoặc pipeline của dự án đã đạt bộ thử.

1. [SAP Help — Select Source and Target Connections for Replication Flows](https://help.sap.com/docs/SAP_DATASPHERE/c8a54ee704e94e15926551293243fd1d/10891192186c4920b08939a7b46adc79.html) — ma trận nguồn/đích và load type; không suy hỗ trợ từ tên connection đơn lẻ. Có [bản nguồn SAP-docs chính thức](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Acquiring-and-Preparing-Data-in-the-Data-Builder/select-source-and-target-connections-for-replication-flows-1089119.md).
2. [SAP Help — Configure the Run Settings of a Replication Flow](https://help.sap.com/docs/SAP_DATASPHERE/c8a54ee704e94e15926551293243fd1d/3f5ba0c5ae3944c1b7279bb989a2a5b5.html) — load type và lựa chọn chạy theo interval/scheduled; lưu cấu hình dùng trong lần thử. Có [bản nguồn SAP-docs chính thức](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Acquiring-and-Preparing-Data-in-the-Data-Builder/configure-the-run-settings-of-a-replication-flow-3f5ba0c.md).
3. [SAP Help — Working With Existing Replication Flow Runs](https://help.sap.com/docs/SAP_DATASPHERE/be5967d099974c69b77f4549425ca4c0/da62e1ee746448e8bc043e1be4377cbe.html?locale=en-US) — hành động trên run và khác biệt pause/resume với stop; kiểm điều kiện phục hồi thực tế.
4. [SAP Learning — Identifying Delta Process Properties](https://learning.sap.com/courses/implementing-data-provisioning-in-sap-bw-4hana/identifying-delta-process-properties) — delta process, record mode, serialization và sự phù hợp của cách cập nhật ADSO; không dùng nhãn after-image/additive thay thế lẫn nhau.
5. [SAP Learning — Recording Transactions in the General Ledger](https://learning.sap.com/courses/applying-business-processes-in-accounting-and-financial-close/recording-transactions-in-the-general-ledger_cb39e0fb-32b2-4950-83d4-f26ee2631535) — giới hạn sửa journal entry đã ghi sổ và giữ đường truy vết gốc/đảo; không dùng fixture để hướng dẫn sửa amount FI.
6. [SAP Help — Analytics Annotations, SAP S/4HANA on-premise 2023](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/44ec04bc8de24103b400d261fde99462/c2dd92fb83784c4a87e16e66abeeacbd.html?locale=en-US&state=PRODUCTION&version=2023.latest) — extraction và CDC automatic/mapping trong phạm vi phiên bản tài liệu.
7. [SAP Help — Monitoring Flows](https://help.sap.com/docs/SAP_DATASPHERE/be5967d099974c69b77f4549425ca4c0/b661ea0766a24c7d839df950330a89fd.html) — monitor, log, metrics và thông tin theo replication object; trạng thái kỹ thuật cần được nối với số liệu.
8. [SAP Help — Securing Data with Data Access Controls](https://help.sap.com/docs/SAP_DATASPHERE/be5967d099974c69b77f4549425ca4c0/a032e51c730147c7a1fcac125b4cfe14.html?locale=en-US) — bảo vệ theo dòng trên đối tượng phù hợp ở Datasphere; không tự coi quyền nguồn là quyền của người đọc bản sao.
